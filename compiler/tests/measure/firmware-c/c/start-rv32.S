/*  RV32 startup for the C images, entered at the flash origin the
 *  emulator's reset jumps to: the global and stack pointers and the trap
 *  vector, .data copied and .bss cleared, the workload run, and a stop at
 *  `bench_done`, where the harness's debugger reads the result.  A trap
 *  stops there too, with status -2.  The empty image measures this
 *  alone. */
    .section .text.reset, "ax"
    .global _start
_start:
    .option push
    .option norelax
    la gp, __global_pointer$
    .option pop
    la sp, __stack_top
    la t0, fault
    csrw mtvec, t0
    la a0, __data_start
    la a1, __data_end
    la a2, __data_load
1:  bgeu a0, a1, 2f
    lw a3, 0(a2)
    sw a3, 0(a0)
    addi a0, a0, 4
    addi a2, a2, 4
    j 1b
2:  la a0, __bss_start
    la a1, __bss_end
3:  bgeu a0, a1, 4f
    sw zero, 0(a0)
    addi a0, a0, 4
    j 3b
4:  call bench_main
    j bench_done
    /*  A trap: status -2, and the same stop. */
    .balign 4
fault:
    la t0, bench_status
    li t1, -2
    sw t1, 0(t0)
    .global bench_done
bench_done:
    j bench_done
