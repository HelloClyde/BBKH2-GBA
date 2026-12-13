"""Exercise a release BDA with the local BBKH2 firmware verification workspace."""
import argparse
from pathlib import Path
import sys
import struct
import tempfile

from elftools.elf.elffile import ELFFile
from PIL import Image
from unicorn.mips_const import UC_MIPS_REG_S0, UC_MIPS_REG_PC, UC_MIPS_REG_SP, UC_MIPS_REG_RA, UC_MIPS_REG_V0
from make_test_rom import make_rom
from make_gb_test_rom import make_rom as make_gb

root = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--h2-workspace", type=Path, required=True)
p.add_argument("--firmware", type=Path, required=True)
p.add_argument("--board", type=int, choices=[4720,4750])
p.add_argument("--format", choices=["gba","gb","gbc"])
p.add_argument("--paged", action="store_true",help="Exercise a 4 MiB GBA image larger than the ROM cache")
p.add_argument("--sd",action="store_true",help="Use a Chinese SD folder")
p.add_argument("--cancel",action="store_true",help="Cancel the native file dialog before starting a core")
p.add_argument("--stalled-clock",action="store_true",help="Keep TCU5 stationary while the GUI clock advances")
args = p.parse_args()
if sum([args.sd,args.paged,args.cancel])>1:
    p.error("Run SD, cancellation and 4 MiB cases separately")
sys.path.insert(0, str(args.h2_workspace))
from verify_sdk import (SdkMachine, GbaHardware, BOARDS, GUI_LOADER,
                        read_segments, read_payload, fat_image, nand_volume,
                        check_native_heap, PyFatFS)
from verify import END, STACK, ARGUMENTS

data = (root/"dist/H2GBA.bda").read_bytes()
payload = read_payload(data)
out = root/("build/cancel" if args.cancel else "build/sd-check" if args.sd else "build/paged" if args.paged else "build/firmware")
if args.stalled_clock:
    out=out.with_name(out.name+"-stalled")
out.mkdir(exist_ok=True)
with (root/"build/release/H2GBA.elf").open("rb") as f:
    symbols = {s.name:s["st_value"] for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols()}

# Stock A: shell resources are read from the owner's recovery ZIP for the test only.
shell = {
    0x1da00: ("FP_XIAO_PIC.dlx","66b0e62841cef308af5459096f5ee851f4ced3ecc3bf77c6068fb2374806b945"),
    0x1db00: ("FP_ZHONG_PIC.dlx","e412e66f2ba556e174c77d9bf9bd9c13cbd48fc77f4808648cd0296e90eb6688"),
    0x1e400: ("NLB_ICON.dlx","ea3240108f4e4dea88b1f60ae87e18b8a362bf3cc14e850173197448813852d7"),
}
lcd_targets = {4720:0x81f7c000, 4750:0x81f7a000}
assert symbols["__app_stack_top"] <= min(lcd_targets.values())

# State byte, raw x/y halfwords, and the seven calibration coefficients.
pen_data={4720:(0x801f1f31,0x8017fc90),4750:(0x801d6f21,0x80187190)}

class Machine(SdkMachine):
    def init_game_input(self):
        kernel=self.config["tables"][2]
        # The SDK fixture normally replaces the calibration function. Execute
        # the real one here, with a non-identity transform and stale GUI caches.
        self.hooks.pop(self.word(kernel+0xfc))
        self.pen_address,matrix=pen_data[self.soc]
        self.write(matrix,struct.pack("<7q",1,0,-48,0,1,-64,4))
        self.touching=False
        self.pen(None)
        self.buttons()
        self.flushes=0
        def flush(*_):
            # This model has no RTOS input queue. Observe the handoff to GUI.
            self.flushes+=1
            return 0
        self.extra_hook(self.word(kernel+0x380),flush)
        self.extra_hook(self.word(kernel+0x268),lambda *_:1)

    def pen(self,point,held=False):
        x,y=point or (0,0)
        event=(12 if held or self.touching else 11) if point else 8
        self.write(self.pen_address,struct.pack("<BHH",event,4*x+48,4*y+64))
        self.touching=bool(point)

    def buttons(self,*scans):
        # Physical right/confirm switches are active low, read by kernel+0x8c.
        if self.soc==4720:
            self.word(0xb0010100,0xffffffff ^ ((106 in scans)<<29) ^ ((28 in scans)<<30))
            self.word(0xb0010300,0xffffffff)
        else:
            self.word(0xb0010200,0xbfffffff ^ ((106 in scans)<<3) ^ ((28 in scans)<<2))

    def native_picker(self):
        _,ui,kernel = self.config["tables"]
        self.word(self.config["globals"][0]-4,self.word(0x81c3000c))
        for routine in (self.word(ui+0x264),self.word(ui+0x270),self.config["ui_helpers"][0]):
            self.hooks.pop(routine,None)
        self.sd(args.sd)
        self.call(self.word(ui),0,0,480,272)
        self.surface=self.call(self.word(kernel+0x7c))
        self.extra_hook(self.word(kernel+0x38c),self.no_operation)
        self.pickers=0
        self.lookups=0
        self.releases=0
        def show(record,*_):
            self.pickers+=1
            assert self.pickers<=2
            assert self.flushes==self.pickers-1
            assert self.string(self.word(record)) == "B:\\GBA\\"
            assert self.string(self.word(record+4)) == "gba;gb;gbc"
            assert self.string(self.word(record+12)) == "选择游戏"
            assert not self.frames or self.pickers==2
            self.dispatches=0
            self.record=record
            self.listbox=None
            # In automatic search mode the first line is the disk, then the file.
            # In folder mode select the second GBA entry, skipping an invalid first ROM.
            keys=[1] if args.cancel or self.pickers==2 else [28]
            actions=[(0x144,0)]
            if not args.cancel and self.pickers==1 and (args.sd or args.paged or self.fmt=="gba"):
                actions.extend([(0x10,108),(0x12,108)])
            actions.append((0xb1,0))  # paint the listbox at idle
            if self.fmt=="gba" and not (args.cancel or args.sd or args.paged):
                point=(125<<16)|100
                self.actions=iter([(0x144,0),(0xb1,0),(1,0x1000,point),(2,0,point),
                                   (0xb1,0),(1,0x1000,point),(2,0,point)])
            else:
                self.actions=iter(actions+[(msg,k) for k in keys for msg in (0x10,0x12)])
        def dispatch(ptr,*_):
            if self.word(ptr+4)==0x120 and self.word(ptr+8)&65535==110:
                self.listbox=self.word(ptr+12)
            self.dispatches+=1
            assert self.dispatches<100
        def message(p,*_):
            # The native selector holds its window in s0 across GetMessage.
            # Leave UI updates, list population and file I/O to the firmware.
            win=self.uc.reg_read(UC_MIPS_REG_S0)
            q=self.word(win+0xf0)
            if self.word(q)==0x2000000:
                action=next(self.actions,None)
                assert action, ("picker waiting",self.dispatches,self.word(self.record+24))
                if action==(0xb1,0):
                    assert self.listbox
                    win=self.listbox
                if action[0] in (1,2):
                    self.pen((100,125) if action[0]==1 else None)
                if action[0]==1 or (action[0]==0x10 and action[1] in (28,1)):
                    self.screenshot("picker" if self.pickers==1 else "reopened",self.surface)
                self.write(p,struct.pack("<7I",win,*action,*([0]*(6-len(action)))))
                return 1
        def lookup(head,index,*_):
            self.lookups+=1
            print("native selection",self.word(self.record+24),index,self.string(self.word(head)),flush=True)
        def release(*_):
            self.releases+=1
        for off,cb in [(0x674,show),(0x66c,lookup),(0x670,release),(0x54,dispatch),(0x30,message)]:
            self.extra_hook(self.word(ui+off),cb)

    def call(self, address, *argv):
        if not hasattr(self,"profile") or address != self.profile["loader"]:
            return super().call(address,*argv)
        uc=self.uc
        uc.reg_write(UC_MIPS_REG_RA, END)
        uc.reg_write(UC_MIPS_REG_SP, STACK)
        for i, reg in enumerate(ARGUMENTS):
            uc.reg_write(reg, argv[i] if i < len(argv) else 0)
        for _ in range(100):
            uc.emu_start(address, END, timeout=60_000_000, count=500_000_000)
            address=uc.reg_read(UC_MIPS_REG_PC)
            if address==END:
                assert uc.reg_read(UC_MIPS_REG_SP)==STACK
                return uc.reg_read(UC_MIPS_REG_V0)
            assert address==symbols["input_frame"], hex(address)
            interrupted=uc.context_save()
            # Do not overwrite the suspended loader's stack.
            import verify_sd
            verify_sd.STACK=STACK-0x10000
            try:
                self.hw.complete_dma()
            finally:
                verify_sd.STACK=STACK
            uc.context_restore(interrupted)
        raise AssertionError("too many interrupts")

    def screenshot(self, name, source=None):
        pixels = self.read(source or lcd_targets[self.soc],480*272*2)
        image=Image.frombytes("RGB",(480,272),pixels,"raw","BGR;16")
        image.save(out/f"{self.soc}-{self.fmt}-{name}.png")

    def message_box(self, window, message, title, flags):
        raise AssertionError(self.string(message))

    def execute(self, fmt, visible):
        self.fmt=fmt
        assert self.desktop_applications().get("GameBoy.bda")=="GameBoy"
        check_native_heap(self)
        hw=GbaHardware(self)
        hw.complete_on_delay=True
        hw.clock_at(0)
        self.init_game_input()
        self.native_picker()
        self.frames=self.ticks=self.events=self.menu=0
        self.audio_irqs=0
        self.signal=False
        # Drive the H2 pen and keyboard independently. Verify both masks
        # after core polling, including a direction slide without a new down.
        pause=(444,35)
        samples={
            1:(None,(),0,0), 2:((94,250),(),0,8),
            3:(None,(),0,0), 4:((62,138),(),0,16),
            5:((98,139),(),0,144), 6:((102,176),(28,),1,128),
            7:((220,120),(),0,0), 8:(None,(),0,0),
            9:((390,202),(),0,1) if visible else ((32,250),(),0,4),
            10:((444,161),(),0,256) if visible else (None,(28,),1,0),
            11:(None,(),0,0),
            **{i:((25,176),(106,),256,64) for i in range(12,15)},
            15:(None,(106,),256,0),
            # Blank taps, sliding off the icon and sliding onto it must all
            # leave gameplay running. Check the former A target when hidden.
            16:((240,80),(),0,0), 17:(None,(),0,0),
            18:(pause,(),0,0), 19:((380,80),(),0,0), 20:(None,(),0,0),
            21:((25,176),(),0,64), 22:(pause,(),0,0), 23:(None,(),0,0),
            24:((444,63) if visible else (444,161),(),0,0), 25:(None,(),0,0),
            # Two deliberate taps with a resume and a direction in between.
            26:(pause,(),0,0), 27:(None,(),0,0),
            28:((62,215),(),0,32), 29:(None,(),0,0),
            30:(pause,(),0,0), 31:(None,(),0,0)
        }
        observed=set()
        def clock(*_):
            if self.frames in samples:
                # o32 layout: two 45-byte arrays, two 32-bit fields, then
                # physical and virtual masks as consecutive uint16_t values.
                pair=self.word(symbols["input"]+100)
                actual=(pair&65535,pair>>16)
                assert actual==samples[self.frames][2:], (self.frames,actual,samples[self.frames])
                observed.add(self.frames)
            self.ticks+=160
            # RTC and system time continue across pause. TCU5 restarts
            # from the value written by the SDK, not from absolute time.
            self.word(hw.RTC_SECONDS,hw.RTC_EPOCH+self.ticks//8192)
            if not args.stalled_clock and self.word(hw.TCU+0x10)&hw.TCU5:
                count=self.word(hw.TCU+0x98)&0xffff
                self.write(hw.TCU+0x98,struct.pack("<H",(count+160)&0xffff))
            self.word(self.profile["tick_counter"],self.ticks*1000//8192)
        self.loading=False
        def loading(*_):
            self.loading=True
        def presented(*_):
            if self.loading:
                self.screenshot("loading")
                self.loading=False
        self.pauses=[]
        def event(*_):
            self.events+=1
            assert self.events<2000, (self.frames,self.menu)
            if self.menu and len(self.pauses)==1:
                # Tap Continue and wait for the next game frame.
                self.pen((100,73) if self.menu==1 else None)
                self.menu=2 if self.menu==1 else 0
            elif self.menu:
                if self.menu==1: self.screenshot("menu")
                # Check all menu pages, save/load, adjust volume, then exit.
                taps=[(100,115),(100,73),(100,190),(310,115),(100,73),(100,190),
                      (310,155),(165,228),(100,190),
                      (310,72),(235,240),(405,240),(100,155),
                      # Change scale and skip, restore display defaults, return.
                      (100,73),(100,115),(100,155),(100,190),
                      (110,250),(375,250),(100 if args.paged else 310,208)]
                step=self.menu-1
                pages={2:"save",4:"saved",8:"load",10:"loaded",16:"volume",
                       20:"keys",22:"toggle",26:"display",36:"about"}
                # Drag the volume slider, without an intervening release or
                # a GUI message. The saved level must use the final coordinate.
                if step==14 and not self.touching:
                    self.pen((350,228))
                    return
                if step in pages: self.screenshot(pages[step])
                x,y=taps[min(step//2,len(taps)-1)]
                self.pen((x,y) if step<2*len(taps) and step%2==0 else None)
                self.menu+=1
            elif self.frames in samples:
                if self.frames==16 and not self.touching:
                    self.screenshot("game")
                point,keys,_,_=samples[self.frames]
                self.pen(point,held=self.frames==4)
                self.buttons(*keys)
            else:
                self.buttons()
        def menu(*_):
            self.pauses.append(self.frames)
            assert not self.touching and self.pauses in ([27],[27,31]), self.pauses
            self.menu=1
            self.buttons()
        self.hw=hw
        # Unicorn executes freshly written instructions even if the real CPU
        # would still see old ones. Check the entire permanent JIT prefix,
        # including memory handlers generated before the BIOS entry point.
        synced=[]
        def code_sync(buffer,offset,length,*_):
            if not self.frames:
                assert self.word(buffer)==self.word(symbols["rom_translation_cache"])
                assert offset+length<=self.word(buffer+4)
                synced.append((offset,offset+length))
        if fmt=="gba":
            self.extra_hook(symbols["h2_code_sync"],code_sync)
        def frame(*_):
            if not self.frames and fmt=="gba":
                watermark=self.word(symbols["rom_cache_watermark"])
                end=0
                for start,stop in sorted(synced):
                    if start<=end:
                        end=max(end,stop)
                assert 0<watermark<=end, ("JIT prefix not synchronized",watermark,synced)
            if self.word(hw.DMA_CONTROL)&1:
                self.audio_irqs+=1
                self.signal |= any(self.read(self.word(hw.DMA_SOURCE),128))
                self.uc.emu_stop()
                return
            self.frames+=1
            assert self.frames<=31, self.pauses
        for name, callback in [("h1_timer_read_ms",clock),("h1_event_fetch",event),
                               ("h1_pause_menu",menu),("h1_loading_step",loading),
                               ("h2_present_full",presented),("input_frame",frame)]:
            self.extra_hook(symbols[name],callback)
        try:
            assert self.launch("GameBoy.bda",payload)==0
            if args.cancel:
                assert self.frames==0 and self.pickers==1 and not self.lookups
                return
            assert self.flushes==1
            assert self.pickers==(2 if args.paged else 1)
            assert self.lookups==1 and self.releases>=1
            with Image.open(out/f"{self.soc}-{fmt}-picker.png") as image:
                # The list header and rows should have been painted by the native GUI.
                assert len(set(image.crop((5,56,475,158)).get_flattened_data()))>30
            assert self.frames==31 and self.menu>=41 and observed==set(samples)
            assert self.pauses==[27,31]
            with Image.open(out/f"{self.soc}-{fmt}-game.png") as display:
                # Probe the white glyphs, independently of the held highlight.
                for x in (439,448):
                    assert display.getpixel((x,35))==(255,255,255)
                assert display.getpixel((444,35))!=(255,255,255)
                assert (display.getpixel((439,161))==(255,255,255))==visible
                assert display.getpixel((25,176))[1]>40
                # All three test ROMs fill their entire screen with nonblack
                # pixels. Include a one-pixel border to catch scaling or offsets.
                w,h=(240,160) if fmt=="gba" else (160,144)
                x,y=(480-w)//2,(272-h)//2
                area=display.crop((x-1,y-1,x+w+1,y+h+1))
                assert area.getbbox()==(1,1,w+1,h+1), (fmt,area.getbbox())
                if fmt=="gba":
                    assert display.getpixel((x,y))[1]>240  # A held
                    assert display.getpixel((240,136))[0]>240
                    assert display.getpixel((0,0))==(0,0,0)
            print("PCM interrupts",self.audio_irqs,"signal",self.signal)
            assert self.audio_irqs>4
            # Native GBK labels must produce foreground pixels on every page.
            for page in ["menu","keys","display","volume","save","load","about","loading"]:
                with Image.open(out/f"{self.soc}-{fmt}-{page}.png") as image:
                    region=(140,88,340,104) if page=="loading" else (18,8,205,24)
                    assert image.crop(region).get_flattened_data().count((255,255,255))>20, page
            if fmt=="gba":
                assert self.signal
        finally:
            print(self.soc,fmt,hex(self.uc.reg_read(UC_MIPS_REG_PC)),self.frames,self.menu,self.events,flush=True)

def test(soc,fmt,images,previous):
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        tmp=Path(tmp)
        name=("中文." if args.sd else "测试.")+fmt
        rom=make_rom(True) if fmt=="gba" else make_gb(fmt=="gbc")
        if args.paged and fmt=="gba":
            rom=rom.ljust(4*1024*1024,b"\xff")
        system={"系统/数据/shell/"+name:images[record] for record,(name,_) in shell.items()}
        if not (args.sd or args.paged):
            system["系统/配置/Search.flg"]=bytes(32)
        a=fat_image(tmp/"a.img",["应用","应用/程序","系统","系统/配置","系统/数据","系统/数据/shell"],
                    {"应用/程序/GameBoy.bda":data,**system})
        # No GBA folder on A:. The SD test also exercises creating B:\GBA.
        files={} if args.sd or args.cancel else {"GBA/忽略.txt":b"excluded","GBA/"+name:rom}
        if fmt=="gba" and not (args.sd or args.cancel or args.paged):
            files={"GBA/01.gba":bytes(8192),**files}
            files["GBA/演示.gb"]=make_gb(False)
            files["GBA/演示.gbc"]=make_gb(True)
        if previous: files["GBA/controls.cfg.s0"]=previous
        b=fat_image(tmp/"b.img",[] if args.sd and not previous else ["GBA"],files)
        sd={"游戏/"+name:rom} if args.sd else {}
        c=fat_image(tmp/"c.img",["游戏"] if args.sd else [],sd)
        if soc==4720:
            a,b=nand_volume(a),nand_volume(b)
        m=Machine(soc,images[BOARDS[soc]["record"]],images[GUI_LOADER[soc][0]],payload,(a,b,c))
        m.word(m.profile["display"],lcd_targets[soc] | 0x20000000)
        try:
            m.execute(fmt,not previous)
        finally:
            checked=tmp/"end.img"
            checked.write_bytes(m.disks[1])
            with PyFatFS(str(checked),offset=16384 if soc==4720 else 0,read_only=True) as fs:
                print(fs.listdir("/GBA"))
                log=fs.readbytes("/GBA/h2gba.log").decode("gbk","replace")
                (out/f"{soc}-{fmt}.log").write_text(log.replace("\r\n","\n"),encoding="utf8")
        if args.cancel:
            assert "ROM_SELECT_END status=0" in log and "CORE_INIT_BEGIN" not in log and "APP_END result=0" in log
            print("PASS cancel",soc,fmt,flush=True)
            return None
        with PyFatFS(str(checked),offset=16384 if soc==4720 else 0,read_only=True) as fs:
            global_data=fs.readbytes("/GBA/controls.cfg.s1" if previous else "/GBA/controls.cfg.s0")
            assert int.from_bytes(global_data[28:],"little")==int(bool(previous))
        assert "INPUT_MODE source=H2_ADC buttons=H2_GPIO" in log
        assert log.count("FIRST_VIDEO frame=")==1
        assert "TIMER_FALLBACK reason=read" not in log
        assert ("TIMER_FALLBACK reason=stalled" in log)==args.stalled_clock
        if args.stalled_clock and fmt=="gba":
            assert log.index("TIMER_FALLBACK")<log.index("FIRST_VIDEO")
        assert "CONFIG_LOAD status=0 enabled=1 scale=0 skip=1" in log
        assert f"PAD_GLOBAL load={int(bool(previous))} right={int(not previous)}" in log
        assert "ROM_SELECT_BEGIN dir=B:\\GBA" in log
        assert log.index("ROM_SELECT_END status=1")<log.index("CORE_INIT_BEGIN")<log.index("ROM_LOAD_BEGIN")
        if not args.sd:
            assert "path=B:\\GBA\\"+name in log
        sidecar=checked
        if args.sd:
            assert "游戏" in log and name in log
            sidecar=tmp/"sd-end.img"
            sidecar.write_bytes(m.disks[2])
        with PyFatFS(str(sidecar),offset=16384 if not args.sd and soc==4720 else 0,read_only=True) as fs:
            base=("/游戏/" if args.sd else "/GBA/")+name
            if not args.sd:
                assert not fs.exists("/GBA/01.gba.cfg.s0")
            config=fs.readbytes(base+".cfg.s0")
            assert struct.unpack_from("<II",config,28+8)==(0,1)  # scale, skip after reset
            assert config[28+20+45]==30
            if fmt=="gba":
                assert fs.readbytes(base+".s0")[28]==0x5a
        assert "APP_END result=0" in log and "errors=0" in log
        assert "AUDIO_OPEN source=32768 ready=1" in log and "AUDIO_CLOSE dropped=0" in log
        assert "STATE_SAVE slot=1 status=1" in log and "STATE_LOAD slot=1 status=1" in log
        assert "SAVE_EXIT_END status=1" in log
        if fmt=="gba":
            assert "JIT_STATE enabled=1" in log
        print("PASS",soc,fmt,"right visible at launch",not previous,flush=True)
        return global_data

records={b["record"]:b["digest"] for b in BOARDS.values()}
records.update({r:d for r,d,_,_ in GUI_LOADER.values()})
records.update({r:d for r,(_,d) in shell.items()})
images=read_segments(args.firmware,records)
for soc in ([args.board] if args.board else BOARDS):
    previous=None
    for fmt in ([args.format] if args.format else ["gba","gb","gbc"]):
        config=test(soc,fmt,images,previous)
        if previous is None: previous=config
