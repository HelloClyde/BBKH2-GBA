"""Pack the original artwork and a fixed 7x12 dot-matrix GameBoy label."""
from PIL import Image, ImageEnhance, ImageOps
from h2_bda import ICON_WIDTH, ICON_HEIGHT, encode_icon

# Seven bits per scanline. The last two rows include the descender of y.
LABEL = (
    (0x3e,0x63,0x60,0x60,0x60,0x6f,0x63,0x63,0x63,0x3e,0,0),  # G
    (0,0,0,0x3e,0x03,0x3f,0x63,0x63,0x67,0x3b,0,0),          # a
    (0,0,0,0x76,0x7f,0x6b,0x6b,0x6b,0x63,0x63,0,0),          # m
    (0,0,0,0x3e,0x63,0x63,0x7f,0x60,0x63,0x3e,0,0),          # e
    (0x7e,0x63,0x63,0x63,0x7e,0x63,0x63,0x63,0x63,0x7e,0,0),  # B
    (0,0,0,0x3e,0x63,0x63,0x63,0x63,0x63,0x3e,0,0),          # o
    (0,0,0,0x63,0x63,0x63,0x63,0x63,0x67,0x3f,0x03,0x3e),    # y
)

def gameboy_icons(artwork):
    with Image.open(artwork) as source:
        art=source.convert("RGBA")
    bounds=art.getchannel("A").point(lambda a: 255 if a>=12 else 0).getbbox()
    art=ImageOps.contain(art.crop(bounds),(64,63),Image.Resampling.LANCZOS)
    frames=[]
    for selected in (False, True):
        frame=Image.new("RGBA",(ICON_WIDTH,ICON_HEIGHT))
        graphic=ImageEnhance.Brightness(art).enhance(1.18) if selected else art
        frame.paste(graphic,((ICON_WIDTH-art.width)//2,(68-art.height)//2))
        bg=(25,68,106,255) if selected else (15,34,57,255)
        edge=(134,212,255,255) if selected else (73,110,149,255)
        pixels=frame.load()
        for y in range(68,88):
            inset=(3,1,1,0)[min(3,y-68,87-y)]
            for x in range(2+inset,70-inset):
                pixels[x,y]=edge if y in (68,87) or x in (2+inset,69-inset) else bg
        # Draw at final resolution. No TTF lookup, interpolation or smoothing.
        for i,glyph in enumerate(LABEL):
            for row,bits in enumerate(glyph):
                for col in range(7):
                    if bits & (64>>col):
                        pixels[5+9*i+col,72+row]=(255,255,255,255)
        frames.append(encode_icon(frame))
    return tuple(frames)
