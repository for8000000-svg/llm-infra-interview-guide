"""Lab 8：测 all-reduce 带宽，验证 ring 通信量公式 busbw = algbw * 2(n-1)/n。
对应真题：腾讯混元“给定张量形状算通信字节数、TP=2 与 TP=4 的差别”，字节“all-reduce 开销怎么算”。
用法：torchrun --nproc_per_node=2 allreduce_bench.py   （再试 4、8；对比 NVLink 与 PCIe 机器）
"""
import os
import torch
import torch.distributed as dist


def main():
    # 先绑定本进程的 GPU，再建 NCCL 通信器，避免通信器建在错误的卡上
    torch.cuda.set_device(int(os.environ["LOCAL_RANK"]))
    dist.init_process_group("nccl")
    rank, world = dist.get_rank(), dist.get_world_size()
    for mb in [1, 8, 64, 256, 1024]:
        n = mb * 1024 * 1024 // 2                       # bf16 元素数
        x = torch.zeros(n, dtype=torch.bfloat16, device="cuda")
        for _ in range(5):
            dist.all_reduce(x)
        torch.cuda.synchronize()
        start, end = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
        iters = 20
        start.record()
        for _ in range(iters):
            dist.all_reduce(x)
        end.record()
        torch.cuda.synchronize()
        t = start.elapsed_time(end) / iters / 1e3       # 秒
        algbw = mb * 1024 * 1024 / t / 1e9
        busbw = algbw * 2 * (world - 1) / world
        if rank == 0:
            print(f"{mb:5d} MB  time={t*1e3:7.3f} ms  algbw={algbw:6.1f} GB/s  busbw={busbw:6.1f} GB/s")
    dist.destroy_process_group()


if __name__ == "__main__":
    main()
