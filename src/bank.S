.section .rodata
.balign 16
.global gunn_pcm
.hidden gunn_pcm
gunn_pcm:
.incbin "bank/pcm.bin"
.section .note.GNU-stack,"",%progbits
