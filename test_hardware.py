"""Tests de réglages sans GPU et sans télécharger de modèle."""
import unittest

from hardware import GPU, Machine, llama_plan, select_gpu, strata_plan


def pc(total=12, free=11, ram=64, available=42, cores=6):
    gpu = GPU(0, "Test", "GPU-a", total * 1024, free * 1024)
    return Machine(gpu, ram * 1024, available * 1024, cores)


class HardwareTests(unittest.TestCase):
    def test_selects_free_vram_and_respects_visibility(self):
        data = ("0, RTX A, GPU-a, 24576, 3200\n"
                "1, RTX B, GPU-b, 12288, 11000\n"
                "2, RTX C, GPU-c, 24576, [N/A]\n")
        gpu, multiple = select_gpu(data)
        self.assertTrue(multiple)
        self.assertEqual(gpu.index, 1)
        self.assertEqual(select_gpu(data, "0")[0].index, 0)
        self.assertEqual(select_gpu(data, "GPU-b")[0].index, 1)
        with self.assertRaises(RuntimeError):
            select_gpu(data, "-1")

    def test_3060(self):
        nine = llama_plan(pc(), "9b")
        eight = llama_plan(pc(), "8b")
        self.assertEqual((nine.context, eight.context), (65536, 16384))
        for plan in [nine, eight]:
            self.assertTrue(plan.vision_gpu)
            self.assertEqual(plan.layers, "auto")
            self.assertIn("--fit-target", plan.arguments())
            self.assertEqual(plan.threads, 6)
        q4 = strata_plan(pc())
        self.assertEqual((q4.context, q4.cache, q4.vision), (32768, 4096, "cpu"))
        self.assertIn("ple-io=direct", q4.arguments(pc()))

    def test_busy_gpu_and_ram(self):
        busy = pc(free=5, available=7, cores=4)
        for name in ("8b", "9b"):
            plan = llama_plan(busy, name)
            self.assertFalse(plan.vision_gpu)
            self.assertEqual(plan.context, 4096)
            self.assertEqual(plan.threads, 4)
            self.assertIn("--no-mmproj-offload", plan.arguments())
        q4 = strata_plan(busy)
        self.assertEqual((q4.context, q4.prefill, q4.cache), (8192, 1024, 0))
        self.assertIn("expert-cache=auto", q4.arguments(busy))

    def test_ram_pressure_alone(self):
        busy = pc(available=6)
        self.assertEqual(llama_plan(busy, "9b").context, 8192)
        self.assertEqual(strata_plan(busy).cache, 0)
        self.assertEqual(strata_plan(busy).context, 8192)

    def test_mixed_and_cpu(self):
        for name, blocks in (("9b", 32), ("8b", 36)):
            mixed = llama_plan(pc(), name, mixed=True)
            self.assertLess(int(mixed.layers), blocks)
            self.assertFalse(mixed.vision_gpu)
            smaller = llama_plan(pc(free=4), name, mixed=True)
            self.assertLess(int(smaller.layers), int(mixed.layers))
            cpu = llama_plan(pc(free=1), name)
            self.assertIn("none", cpu.arguments())

    def test_midrange_and_large(self):
        mid = pc(8, 7, 32, 18)
        large = pc(24, 22, 96, 70, 24)
        self.assertEqual(strata_plan(mid).context, 16384)
        self.assertEqual(strata_plan(mid).cache, 1024)
        self.assertEqual(strata_plan(large).vision, "gpu")
        self.assertEqual(strata_plan(large).context, 65536)
        self.assertEqual(llama_plan(large, "8b").context, 65536)
        self.assertEqual(llama_plan(large, "8b").threads, 12)


if __name__ == "__main__":
    unittest.main()
