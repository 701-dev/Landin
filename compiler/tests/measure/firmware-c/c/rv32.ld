/*  The RV32 C images' map: the sifive_e machine's flash at 0x20400000,
 *  where its reset jumps, and its 16 KiB of RAM, as the Landin images'
 *  RISC-V reference has them.  Flash is given 256 KiB, so that a C image
 *  larger than the reference's 32 KiB is still measured; the report says
 *  which exceed it. */
MEMORY {
  FLASH (rx) : ORIGIN = 0x20400000, LENGTH = 256K
  RAM (rwx) : ORIGIN = 0x80000000, LENGTH = 16K
}
ENTRY(_start)
SECTIONS {
  .text : {
    *(.text.reset)
    *(.text .text.*)
    *(.rodata .rodata.* .srodata .srodata.*)
    . = ALIGN(4);
  } > FLASH
  .data : {
    . = ALIGN(4); __data_start = .;
    *(.data .data.*)
    __global_pointer$ = . + 0x800;
    *(.sdata .sdata.*)
    . = ALIGN(4); __data_end = .;
  } > RAM AT > FLASH
  __data_load = LOADADDR(.data);
  .bss (NOLOAD) : { . = ALIGN(4); __bss_start = .; *(.sbss .sbss.* .bss .bss.* COMMON) . = ALIGN(4); __bss_end = .; } > RAM
  __heap_start = .;
  __stack_top = ORIGIN(RAM) + LENGTH(RAM);
}
