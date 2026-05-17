TARGET   = finder
MCU      = cortex-m4
ARCH     = -mcpu=$(MCU) -mthumb -mfpu=fpv4-sp-d16 -mfloat-abi=hard
SRCS     = main.c uart.c io.c jedec.c jtag.c swd.c fake.c cmd.c startup.c
OBJS     = $(SRCS:.c=.o)

CFLAGS   = $(ARCH) -O2 -ffunction-sections -fdata-sections -Wall -Wextra \
           -fno-builtin -nostdlib -std=c11
LDFLAGS  = $(ARCH) -T$(TARGET).ld -nostartfiles -nostdlib \
           -Wl,--gc-sections -Wl,-Map=$(TARGET).map

CC       = arm-none-eabi-gcc
OBJCOPY  = arm-none-eabi-objcopy
SIZE     = arm-none-eabi-size

.PHONY: all clean flash

all: $(TARGET).bin

$(TARGET).elf: $(OBJS) $(TARGET).ld
	$(CC) $(LDFLAGS) $(OBJS) -o $@
	$(SIZE) $@

$(TARGET).bin: $(TARGET).elf
	$(OBJCOPY) -O binary $< $@
	@ls -l $@

%.o: %.c
	$(CC) $(CFLAGS) -c $< -o $@

flash: $(TARGET).bin
	st-flash --reset write $(TARGET).bin 0x08000000

clean:
	rm -f *.o *.elf *.bin *.map
