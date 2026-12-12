ENTRY(h2_entry)
SECTIONS {
  . = 0x81c30040;
  .entry : { KEEP(*(.text.h2_entry)) }
  .text : { *(.text*) }
  .rodata : { *(.rodata*) }
  .data : { *(.data*) *(.sdata*) }
  .init_array : {
    __init_array_start = .;
    KEEP(*(SORT_BY_INIT_PRIORITY(.init_array.*))) KEEP(*(.init_array))
    __init_array_end = .;
  }
  .got : { *(.got*) }
  . = ALIGN(16);
  .bss (NOLOAD) : {
    __h2_bss_start = .;
    *(.bss*) *(.sbss*) *(COMMON)
    . = ALIGN(16);
    __app_stack_bottom = .;
    . += 0x20000;
    __app_stack_top = .;
    __h2_bss_end = .;
  }
  ASSERT(__h2_bss_end <= 0x81f7a000, "H2 image overlaps reserved LCD memory")
  ASSERT(h2_entry == 0x81c30040, "H2 BDA entry moved by input alignment")
  /DISCARD/ : { *(.comment*) *(.note*) *(.MIPS.abiflags*) *(.reginfo*) *(.eh_frame*) }
}
