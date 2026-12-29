#!/usr/bin/env python3
"""Give the Keyboard Pack HID-over-I2C nodes a standard interrupt.

The stock dtbo describes the two pogo MCUs (touchpad at i2c-0/0x60, keyboard at
i2c-1/0x61) with Lenovo's downstream binding only:

    mcu_pogo@60 { compatible = "hid-over-i2c"; irq-gpio = <&tlmm 93 0>; ... };
    mcu_pogo@61 { compatible = "hid-over-i2c"; irq-gpio = <&tlmm 96 0>; ... };

i2c-hid in the 4.19.325 kernel only uses client->irq, so probe fails with
"HID over i2c has not been provided an Int IRQ" (-EINVAL) and the keyboard and
touchpad stay dead. This adds, to every overlay entry that has the nodes,

    mcu_pogo@60 { interrupts-extended = <&tlmm 93 IRQ_TYPE_NONE>; };
    mcu_pogo@61 { interrupts-extended = <&tlmm 96 IRQ_TYPE_EDGE_FALLING>; };

(the values lenovo/bengal.dtsi in the kernel tree uses) plus the matching
__fixups__ entries. Adding a property changes the blob size, so unlike
dtbo-ajustes.py this cannot be done in place: the affected entries are
decompiled and recompiled with dtc and the DT table is rebuilt. Entries without
the nodes are copied byte for byte. Run it after dtbo-ajustes.py.

Needs dtc (device-tree-compiler) in PATH.

Usage: dtbo-mcu-pogo-irq.py dtbo-in.img dtbo-out.img
"""
import re
import struct
import subprocess
import sys

DT_TABLE_MAGIC = 0xD7B7AB1E

# node address -> (tlmm gpio, irq type)
IRQS = {
    "60": (0x5D, 0x00),  # touchpad, IRQ_TYPE_NONE
    "61": (0x60, 0x02),  # keyboard, IRQ_TYPE_EDGE_FALLING
}


def dtc(args, data):
    return subprocess.run(["dtc", "-q"] + args, input=data, capture_output=True, check=True).stdout


def patch_dts(dts, index):
    for addr, (gpio, trigger) in IRQS.items():
        node = re.compile(
            r"(mcu_pogo@%s \{.*?\n)(\s*)(irq-gpio = <0xffffffff 0x%02x 0x00>;\n)" % (addr, gpio), re.S)
        m = node.search(dts)
        assert m, "entry %d: mcu_pogo@%s with irq-gpio %d not found" % (index, addr, gpio)
        end = dts.index("};", m.end())
        assert "interrupts" not in dts[m.start():end], "entry %d: already has an interrupt" % index
        prop = "%sinterrupts-extended = <0xffffffff 0x%02x 0x%02x>;\n" % (m.group(2), gpio, trigger)
        dts = dts[:m.end()] + prop + dts[m.end():]

        fixup = re.compile(r"(/fragment@\d+/__overlay__/mcu_pogo@%s):irq-gpio:0" % addr)
        assert len(fixup.findall(dts)) == 1, "entry %d: tlmm fixup for mcu_pogo@%s" % (index, addr)
        dts = fixup.sub(lambda f: f.group(0) + r"\0" + f.group(1) + ":interrupts-extended:0", dts)
    return dts


def main(src, dst):
    blob = open(src, "rb").read()
    magic, total, hsize, esize, count, eoff, page, version = struct.unpack_from(">8I", blob, 0)
    assert magic == DT_TABLE_MAGIC, "not a dtbo image"
    assert hsize == 32 and esize == 32 and eoff == 32, "unexpected DT table layout"

    entries, patched = [], 0
    for i in range(count):
        fields = list(struct.unpack_from(">8I", blob, eoff + i * esize))
        fdt = blob[fields[1]:fields[1] + fields[0]]
        dts = dtc(["-I", "dtb", "-O", "dts"], fdt).decode()
        if "mcu_pogo@" in dts:
            fdt = dtc(["-I", "dts", "-O", "dtb"], patch_dts(dts, i).encode())
            patched += 1
            print("entry %d: patched" % i)
        entries.append((fields, fdt))
    assert patched, "no entry has mcu_pogo nodes"

    out = bytearray(eoff + count * esize)
    for i, (fields, fdt) in enumerate(entries):
        struct.pack_into(">8I", out, eoff + i * esize, len(fdt), len(out), *fields[2:])
        out += fdt
    struct.pack_into(">8I", out, 0, magic, len(out), hsize, esize, count, eoff, page, version)
    if len(out) < len(blob):  # keep the padded size of the input image
        out += b"\0" * (len(blob) - len(out))
    open(dst, "wb").write(out)
    print("%d of %d entries patched, wrote %s" % (patched, count, dst))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
