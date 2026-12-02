"""GPU 健全性診断（SLURM の割り当て内で実行する）。物理番号は決め打ちせず、割り当てられた可視デバイスを使う。
出力: JSON（stdout の最後の行）。致命的な異常（FAIL）が 1 つでもあれば status=FAIL。"""
import json, os, subprocess, sys, time, glob, re
res = dict(checks=[], status="PASS", warnings=[], failures=[])
def rec(name, ok, detail="", warn=False):
    res["checks"].append(dict(name=name, ok=bool(ok), detail=str(detail)[:500], warn=bool(warn)))
    if not ok:
        (res["warnings"] if warn else res["failures"]).append(f"{name}: {detail}")
def sh(cmd):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=60)
    return p.returncode, (p.stdout + p.stderr).strip()

# 1) SLURM の割り当てと可視デバイス
env = {k: os.environ.get(k) for k in ("SLURM_JOB_ID", "SLURM_JOB_GPUS", "SLURM_STEP_GPUS", "SLURM_GPUS_ON_NODE", "CUDA_VISIBLE_DEVICES", "GPU_DEVICE_ORDINAL", "SLURMD_NODENAME")}
res["env"] = env; res["hostname"] = os.uname().nodename
rec("SLURM ジョブ内で実行している", env["SLURM_JOB_ID"] is not None, f"SLURM_JOB_ID={env['SLURM_JOB_ID']}")
alloc = env["SLURM_STEP_GPUS"] or env["SLURM_JOB_GPUS"] or ""
alloc_list = [x for x in alloc.split(",") if x != ""]
rec("SLURM が割り当てた GPU がちょうど 1 枚", len(alloc_list) == 1, f"割り当て={alloc!r}（SLURM_GPUS_ON_NODE={env['SLURM_GPUS_ON_NODE']}）")
cvd = env["CUDA_VISIBLE_DEVICES"]
rec("CUDA_VISIBLE_DEVICES が設定され、1 枚だけを指す", cvd not in (None, "") and len([x for x in cvd.split(",") if x]) == 1, f"CUDA_VISIBLE_DEVICES={cvd!r}")
# 2) nvidia-smi
rc, out = sh("nvidia-smi -L")
res["nvidia_smi_L"] = out
n_smi = len([l for l in out.splitlines() if l.startswith("GPU ")])
rec("nvidia-smi -L が成功し、可視デバイスが 1 枚", rc == 0 and n_smi == 1 and "Unable" not in out and "ERR" not in out, f"rc={rc} 台数={n_smi} 出力={out[:300]}")
def q(fields):
    rc, out = sh(f"nvidia-smi --query-gpu={fields} --format=csv,noheader,nounits")
    lines = [l for l in out.splitlines() if not l.startswith("Unable to determine")]   # 他デバイスのエラー行は別に記録
    vals = [v.strip() for v in lines[-1].split(",")] if lines else []
    ks = fields.split(",")
    return rc, out, (dict(zip(ks, vals)) if len(vals) == len(ks) else {})
rc, out, smi = q("index,name,uuid,pci.bus_id,memory.total,memory.used")
res["nvidia_smi_query_core"] = out
rec("nvidia-smi --query-gpu（基本項目）が成功し、1 枚分の値が取れる", rc == 0 and bool(smi), f"rc={rc} {out[:300]}")
_, out_t, tele = q("temperature.gpu,power.draw,utilization.gpu")
_, out_e, ecc = q("ecc.errors.uncorrected.volatile.total,ecc.errors.corrected.volatile.total")
_, out_s, slow = q("clocks_event_reasons.hw_slowdown")
if not slow: _, out_s, slow = q("clocks_throttle_reasons.hw_slowdown")
res["nvidia_smi_query_extra"] = dict(telemetry=out_t, ecc=out_e, slowdown=out_s)
res["smi"] = dict(smi, **tele, **ecc, **slow)
allv = " ".join(list(tele.values()) + list(ecc.values()) + list(slow.values()) + [out_t, out_e, out_s]).lower()
rec("GPU が『リセットが必要（GPU requires reset）』『Unknown Error』『ERR』の状態でない", not any(w in allv for w in ("requires reset", "unknown error", "err!", "fallen off")), f"telemetry={out_t[:200]}")
if smi:
    mu = smi["memory.used"]
    rec("メモリ使用が小さい（他のプロセスが使っていない）", mu.isdigit() and int(mu) < 2048, f"memory.used={mu} MiB")
    tele_bad = [k for k, v in tele.items() if "N/A" in v or "ERR" in v or "[" in v]
    rec("温度・電力・使用率が取得できる", not tele_bad and bool(tele), f"取得不可: {tele_bad}（値: {tele}）", warn=True)
    eu = ecc.get("ecc.errors.uncorrected.volatile.total", "")
    if eu.strip().lstrip("-").isdigit():
        rec("ECC 訂正不能エラーが 0", int(eu) == 0, f"uncorrected(volatile)={eu}")
    else:
        rec("ECC の値が取得できる", False, f"uncorrected(volatile)={eu!r}", warn=True)
    sl = " ".join(slow.values())
    rec("HW スローダウンなし", all(v.strip() != "Active" for v in slow.values()), f"hw_slowdown={sl!r}", warn=True)   # 2026-11-15 修正: 旧版は "Not Active" にも反応した（誤警告）
# 割り当て番号（物理）と可視デバイスの PCI バス ID の突き合わせ（/proc は cgroup でも見えることが多い）
procs = sorted(glob.glob("/proc/driver/nvidia/gpus/*"))
phys_bus = [os.path.basename(p).lower() for p in procs]
res["phys_bus_ids"] = phys_bus
if len(alloc_list) == 1 and alloc_list[0].isdigit() and phys_bus and smi:
    i = int(alloc_list[0])
    if i < len(phys_bus):
        vis = smi["pci.bus_id"].lower()
        rec("可視デバイスの PCI バス ID が、割り当てられた物理 GPU と一致", vis.endswith(phys_bus[i][-12:]) or phys_bus[i].endswith(vis[-12:]), f"割り当て index={i} → {phys_bus[i]}、可視={vis}")
    else:
        rec("割り当て index が物理 GPU の範囲内", False, f"index={i} 物理={phys_bus}", warn=True)
rc, out = sh("dmesg 2>&1 | grep -i -E 'NVRM|Xid' | tail -5")
res["dmesg"] = out
if "Operation not permitted" in out or "permission" in out.lower() or "read kernel buffer failed" in out:
    rec("dmesg で GPU 障害（Xid）の有無を確認", False, "dmesg を読めない（権限）", warn=True)
else:
    rec("dmesg に NVRM/Xid の直近の記録がない", out.strip() == "", out[:300])

# 3) PyTorch の CUDA 初期化と小規模演算
try:
    import torch
    res["torch"] = dict(version=torch.__version__, cuda=torch.version.cuda)
    t0 = time.time()
    ok = torch.cuda.is_available()
    rec("torch.cuda.is_available()", ok, f"{ok}")
    if ok:
        rec("torch.cuda.device_count() == 1", torch.cuda.device_count() == 1, f"{torch.cuda.device_count()}")
        pr = torch.cuda.get_device_properties(0)
        tuuid = str(getattr(pr, "uuid", ""))
        res["torch_device"] = dict(name=pr.name, uuid=tuuid, total_memory=pr.total_memory, capability=f"{pr.major}.{pr.minor}")
        smi_uuid = smi.get("uuid", "").replace("GPU-", "").lower() if smi else ""
        rec("PyTorch が見ているデバイスと nvidia-smi の UUID が一致", bool(smi_uuid) and smi_uuid in tuuid.lower().replace("gpu-", ""), f"torch={tuuid} smi={smi.get('uuid')}")
        res["gpu_uuid"] = smi.get("uuid") or tuuid
        dev = torch.device("cuda:0")   # 「割り当てられた可視デバイスの 0 番目」。物理番号ではない
        torch.manual_seed(0)
        a = torch.randn(2048, 2048); b = torch.randn(2048, 2048)
        torch.backends.cuda.matmul.allow_tf32 = False
        c_cpu = a @ b; c_gpu = (a.to(dev) @ b.to(dev)).cpu(); torch.cuda.synchronize()
        rel = ((c_cpu - c_gpu).abs().max() / c_cpu.abs().max()).item()
        rec("fp32 行列積が CPU の結果と一致（相対最大誤差 < 1e-4）", rel < 1e-4, f"rel={rel:.3e}")
        cb = (a.to(dev).bfloat16() @ b.to(dev).bfloat16()).float().cpu()
        relb = ((c_cpu - cb).abs().max() / c_cpu.abs().max()).item()
        rec("bf16 行列積が fp32 参照に近い（相対最大誤差 < 5e-2）", relb < 5e-2, f"rel={relb:.3e}")
        x = torch.randn(1024, 4096, device=dev); sm = torch.softmax(x, dim=-1).sum(-1)
        rec("softmax の和が 1", (sm - 1).abs().max().item() < 1e-5, f"maxdev={(sm-1).abs().max().item():.2e}")
        rec("NaN/Inf がない", bool(torch.isfinite(c_gpu).all()) and bool(torch.isfinite(cb).all()), "")
        # 同じ演算の反復でビット一致（サイレントな不整合の検出）
        ag, bg = a.to(dev), b.to(dev); ref = ag @ bg
        same = all(torch.equal(ref, ag @ bg) for _ in range(50)); torch.cuda.synchronize()
        rec("同一の行列積を 50 回繰り返して結果がビット一致", same, "")
        # メモリ: 4 GiB を確保し、パターンの書き込みと読み戻しを検証
        free, total = torch.cuda.mem_get_info()
        n = min(4 * 2**30, int(free * 0.3)) // 4
        buf = torch.arange(n, device=dev, dtype=torch.int32); torch.cuda.synchronize()
        exp = (n - 1) * n // 2
        s = int(buf.to(torch.int64).sum().item())
        spot = buf[::max(1, n // 1000)].cpu(); idx = torch.arange(0, n, max(1, n // 1000), dtype=torch.int32)
        rec("GPU メモリ（約 %.1f GiB）の書き込みと読み戻しが一致" % (n * 4 / 2**30), s == exp and torch.equal(spot, idx), f"sum={s} 期待={exp}")
        del buf; torch.cuda.empty_cache()
        rec("CUDA 初期化から演算までの所要時間が妥当（< 120 秒）", time.time() - t0 < 120, f"{time.time()-t0:.1f}s", warn=True)
except Exception as e:
    rec("PyTorch での診断が例外なく完了", False, f"{type(e).__name__}: {e}")
# 同一環境の要求（任意）: 環境変数 REQUIRE_GPU_UUID / REQUIRE_NODE / REQUIRE_DRIVER が設定されている場合、一致しなければ FAIL
req_uuid = os.environ.get("REQUIRE_GPU_UUID"); req_node = os.environ.get("REQUIRE_NODE"); req_drv = os.environ.get("REQUIRE_DRIVER")
if req_uuid or req_node or req_drv:
    res["same_env_requirement"] = dict(uuid=req_uuid, node=req_node, driver=req_drv)
    cur_uuid = (res.get("smi") or {}).get("uuid") or res.get("gpu_uuid") or ""
    if req_uuid: rec("【同一環境】GPU の UUID が要求と一致", cur_uuid.replace("GPU-", "").lower() == req_uuid.replace("GPU-", "").lower(), f"要求={req_uuid} 現在={cur_uuid}")
    if req_node: rec("【同一環境】ノードが要求と一致", res.get("hostname") == req_node, f"要求={req_node} 現在={res.get('hostname')}")
    if req_drv:
        rcd, outd = sh("nvidia-smi --query-gpu=driver_version --format=csv,noheader")
        rec("【同一環境】ドライバの版が要求と一致", rcd == 0 and outd.strip().splitlines()[-1].strip() == req_drv, f"要求={req_drv} 現在={outd.strip()[-40:]}")
res["status"] = "FAIL" if res["failures"] else ("PASS_WITH_WARN" if res["warnings"] else "PASS")
print("DIAG_JSON=" + json.dumps(res, ensure_ascii=False))
