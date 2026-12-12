    .set noreorder
    .section .text.h2_main,"ax",@progbits
    .align 2
    .globl h2_main
    .type h2_main, @function
h2_main:
    addiu $sp, $sp, -32
    sw $ra, 28($sp)
    move $t3, $sp
    lui $sp, %hi(__app_stack_top)
    addiu $sp, $sp, %lo(__app_stack_top)
    addiu $sp, $sp, -32
    sw $t3, 24($sp)
    jal h1_run_init_array
    nop
    jal h1_app_main
    nop
    lw $sp, 24($sp)
    lw $ra, 28($sp)
    jr $ra
    addiu $sp, $sp, 32
    .size h2_main, .-h2_main
