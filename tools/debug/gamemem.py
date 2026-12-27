"""Drive a headless PPSSPP run from Python and read or write game RAM (PPSSPP has no Lua).
usage: python -X utf8 tools/debug/gamemem.py ISO OUT ROUTE      (play ROUTE, print the game's flow variables)
Library: `with Game(iso, out) as g: g.play("1500 -;6 start"); g.flow(); g.shot("a.png"); g.u32(addr); g.poke32(a, v)`."""
import base64
import struct
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from skill import SKILL

sys.path.append(str(Path(SKILL) / "scripts"))
import psp

MODE = 0x0958E7E0        # main loop state: 0 boot, 10 logos, 0x1F4 load flow script, 0x1FE run it, 0x208 wait
GLOBALS_PTR = 0x0999EF3C  # -> game work; +0x16A60 event category, +0x16A64 event number


class Game:
    def __init__(self, iso, out, state=None, memstick=None):
        import shutil
        ms = memstick or str(Path(out) / "memstick")
        if not memstick:
            shutil.rmtree(ms, ignore_errors=True)
        self.run = psp.Run(psp.find_emu(None), str(iso), str(out), state, memstick=ms)
        self.run.ws.s.settimeout(300)
        self.f = 0
        self.breaks = {}   # address -> fn(game), run while the CPU is stopped there

    def breakpoint(self, addr, fn):
        self.run.ws.call("cpu.breakpoint.add", address=addr)
        self.breaks[addr] = fn

    def regs(self):
        """The general registers of the current thread by name (a0, t0, ra, pc...)."""
        r = self.run.ws.call("cpu.getAllRegs")["categories"][0]
        return dict(zip(r["registerNames"], r["uintValues"]))

    def set_reg(self, name, value):
        self.run.ws.call("cpu.setReg", name=name, value=value)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.run.close()

    def play(self, route):
        """Play a route string from the current frame."""
        for n, keys in psp.parse_route(route):
            self.run.press(keys)
            self.f += n
            self._run_to(self.f)

    def poke(self, expression):
        """Write 32-bit values: "ADDR=VALUE,VALUE.." or "*PTR+OFFSET=VALUE.." (all hex; *PTR follows a pointer)."""
        where, values = expression.split("=")
        base, _, offset = where.lstrip("*").partition("+")
        address = int(base, 16)
        if where.startswith("*"):
            address = self.u32(address)
        for i, value in enumerate(values.split(",")):
            self.poke32(address + int(offset or "0", 16) + 4 * i, int(value, 16))

    def step(self, step):
        """One step of a scene's route: presses, or `poke EXPRESSION` (docs/re/debug.md lists what is where)."""
        if step.strip().startswith("poke "):
            self.poke(step.strip()[5:])
        else:
            self.play(step)

    def reload(self, state):
        """Go back to a savestate without starting the emulator again."""
        self.run.press(())
        self.run.ws.call("game.state.load", path=str(state), wait=True)
        self.run.base = self.run.ws.call("cpu.status")["us"]
        self.f = 0

    def _run_to(self, frame):
        if not self.breaks:
            return self.run.run_to(frame)
        target = self.run.base + round(frame * psp.FRAME_US)
        while True:
            st = self.run.ws.call("cpu.status")
            if st["us"] >= target - 100:
                return
            if st["stepping"]:
                self.run.ws.call("cpu.runUntilTime", us=target)
            self.run.wait_stop(target)
            pc = self.run.ws.call("cpu.status")["pc"]
            if pc in self.breaks:
                self.breaks[pc](self)

    def shot(self, name):
        return self.run.shot(name)

    def read(self, addr, size):
        return self.run.ws.mem(addr, size)

    def u32(self, addr):
        return struct.unpack("<I", self.read(addr, 4))[0]

    def write(self, addr, data):
        self.run.ws.call("memory.write", address=addr, base64=base64.b64encode(data).decode())

    def poke32(self, addr, value):
        self.write(addr, struct.pack("<I", value & 0xFFFFFFFF))

    def flow(self):
        mode = self.u32(MODE)
        work = self.u32(GLOBALS_PTR)
        if not work:
            return {"mode": hex(mode)}
        cat, num = struct.unpack("<2i", self.read(work + 0x16A60, 8))
        return {"mode": hex(mode), "cat": cat, "num": num}


if __name__ == "__main__":
    iso, out, route = sys.argv[1:]
    with Game(iso, out) as g:
        for step in route.split(";"):
            g.play(step)
            print(g.f, step.strip(), g.flow())
        g.shot("final.png")
