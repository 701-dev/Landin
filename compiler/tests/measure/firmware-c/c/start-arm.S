/*  Cortex-M0 startup for the C images: the vector table's stack pointer,
 *  reset and fourteen exceptions, then .data copied and .bss cleared, the
 *  workload run, and a stop at `bench_done`, where the harness's
 *  debugger reads the result.  An exception stops there too, with status
 *  -2.  The empty image measures this alone. */
    .syntax unified
    .cpu cortex-m0
    .thumb
    .section .vectors, "a"
    .word __stack_top
    .word reset + 1
    .rept 14
    .word fault + 1
    .endr

    .section .text.reset, "ax"
    .thumb_func
    .global reset
reset:
    ldr r0, =__data_start
    ldr r1, =__data_end
    ldr r2, =__data_load
1:  cmp r0, r1
    bhs 2f
    ldr r3, [r2]
    str r3, [r0]
    adds r0, #4
    adds r2, #4
    b 1b
2:  ldr r0, =__bss_start
    ldr r1, =__bss_end
    movs r3, #0
3:  cmp r0, r1
    bhs 4f
    str r3, [r0]
    adds r0, #4
    b 3b
4:  bl bench_main
    b bench_done
    /*  A fault or interrupt: status -2, and the same stop. */
    .thumb_func
fault:
    ldr r0, =bench_status
    movs r1, #2
    rsbs r1, r1, #0
    str r1, [r0]
    .thumb_func
    .global bench_done
bench_done:
    b bench_done
