/*  The Cortex-M0 C images' map: the microbit machine's flash at 0 and its
 *  16 KiB of RAM, the Landin images' constrained reference has the same
 *  RAM.  Flash is given the machine's 256 KiB, so that a C image larger
 *  than the reference's 32 KiB is still measured; the report says which
 *  exceed it. */
MEMORY {
  FLASH (rx) : ORIGIN = 0, LENGTH = 256K
  RAM (rwx) : ORIGIN = 0x20000000, LENGTH = 16K
}
ENTRY(reset)
SECTIONS {
  .text : {
    KEEP(*(.vectors))
    *(.text.reset)
    *(.text .text.*)
    *(.rodata .rodata.*)
    . = ALIGN(4);
  } > FLASH
  .ARM.exidx : { *(.ARM.exidx*) } > FLASH
  .data : { . = ALIGN(4); __data_start = .; *(.data .data.*) . = ALIGN(4); __data_end = .; } > RAM AT > FLASH
  __data_load = LOADADDR(.data);
  .bss (NOLOAD) : { . = ALIGN(4); __bss_start = .; *(.bss .bss.* COMMON) . = ALIGN(4); __bss_end = .; } > RAM
  __heap_start = .;
  __stack_top = ORIGIN(RAM) + LENGTH(RAM);
  /DISCARD/ : { *(.ARM.attributes.discard) }
}
