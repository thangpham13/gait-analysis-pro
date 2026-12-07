"""
calib_04_phan_tich_sai_so.py
Buoc phan tich - Tinh sai so giua gia tri THAM CHIEU (ref) va gia tri HE THONG do (sys).

Dau vao: file CSV theo mau "mau_ghi_so_lieu_calib.csv", moi dong la 1 cap do:
  phase, mode, condition, subject_id, target_deg, trial, ref_deg, sys_deg, note
  - phase     : A_phantom / B_lech_mat_phang / C_goniometer / D_dong_hoc / E_lap_lai ...
  - mode      : marker / mediapipe / mediapipe_vs_marker ...
  - condition : dieu kien (vd: tam_khung, mep_trai, yaw_10 ...)
  - ref_deg   : gia tri tham chieu (thuoc do goc / goniometer / he thong marker)
  - sys_deg   : gia tri he thong cua ban
  QUY UOC: ca ref_deg va sys_deg deu ghi theo GOC GAP GOI (0 = duoi thang).
  Neu sys_deg ban chep tu phan mem la "goc trong" (180 = duoi thang), them --sys_is_included_angle.

Dau ra (thu muc --out_dir):
  tong_hop_sai_so.csv  - theo nhom (phase, mode, condition): n, ME (bias), SD, MAE, RMSE,
                         Bland-Altman 95% LoA, ICC(2,1) va ICC(3,1), duong hoi quy sys = a*ref + b
  theo_goc_muc_tieu.csv - sai so theo tung goc muc tieu (bang kieu Table 1 cua paper)
  bland_altman_<nhom>.png

Cach dung:
  python calib_04_phan_tich_sai_so.py --csv so_lieu_calib.csv --out_dir ket_qua_calib
  python calib_04_phan_tich_sai_so.py --csv so_lieu_calib.csv --group phase mode
"""
import argparse
import os

import numpy as np
import pandas as pd


def icc_two_raters(ref, sys):
    """ICC cho n doi tuong x k=2 'nguoi do' (ref, sys), single measurement.
    ICC(2,1): two-way random, absolute agreement  (McGraw & Wong ICC(A,1))
    ICC(3,1): two-way mixed, consistency          (McGraw & Wong ICC(C,1))"""
    Y = np.column_stack([ref, sys]).astype(float)
    n, k = Y.shape
    if n < 3:
        return np.nan, np.nan
    gm = Y.mean()
    ss_r = k * np.sum((Y.mean(axis=1) - gm) ** 2)
    ss_c = n * np.sum((Y.mean(axis=0) - gm) ** 2)
    ss_t = np.sum((Y - gm) ** 2)
    ss_e = ss_t - ss_r - ss_c
    msr = ss_r / (n - 1)
    msc = ss_c / (k - 1)
    mse = ss_e / ((n - 1) * (k - 1))
    icc2 = (msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n)
    icc3 = (msr - mse) / (msr + (k - 1) * mse)
    return float(icc2), float(icc3)


def summarize(g):
    d = (g["sys_deg"] - g["ref_deg"]).to_numpy(float)
    ref = g["ref_deg"].to_numpy(float)
    sys = g["sys_deg"].to_numpy(float)
    n = len(d)
    me = d.mean()
    sd = d.std(ddof=1) if n > 1 else np.nan
    icc2, icc3 = icc_two_raters(ref, sys)
    if n >= 3 and np.ptp(ref) > 0:
        a, b = np.polyfit(ref, sys, 1)
    else:
        a, b = np.nan, np.nan
    return pd.Series({
        "n": n,
        "ME_bias_deg": me,
        "SD_diff_deg": sd,
        "MAE_deg": np.abs(d).mean(),
        "RMSE_deg": np.sqrt(np.mean(d ** 2)),
        "max_abs_err_deg": np.abs(d).max(),
        "LoA_low_deg": me - 1.96 * sd if n > 1 else np.nan,
        "LoA_high_deg": me + 1.96 * sd if n > 1 else np.nan,
        "ICC2_1_absolute": icc2,
        "ICC3_1_consistency": icc3,
        "slope_a": a,
        "intercept_b": b,
    })


def bland_altman_png(g, title, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ref = g["ref_deg"].to_numpy(float)
    sys = g["sys_deg"].to_numpy(float)
    m = (ref + sys) / 2
    d = sys - ref
    me, sd = d.mean(), d.std(ddof=1)
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.scatter(m, d, s=14, alpha=0.7)
    for y, ls, lab in [(me, "-", f"bias {me:+.2f}"), (me + 1.96 * sd, "--", f"+1.96SD {me + 1.96 * sd:+.2f}"),
                       (me - 1.96 * sd, "--", f"-1.96SD {me - 1.96 * sd:+.2f}")]:
        ax.axhline(y, ls=ls, lw=1, color="gray")
        ax.text(ax.get_xlim()[1], y, " " + lab, va="center", fontsize=8)
    ax.axhline(0, lw=0.5, color="black")
    ax.set_xlabel("Trung binh (ref + sys)/2 (do)")
    ax.set_ylabel("Chenh lech sys - ref (do)")
    ax.set_title(title, fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--out_dir", default="ket_qua_calib")
    ap.add_argument("--group", nargs="+", default=["phase", "mode", "condition"])
    ap.add_argument("--sys_is_included_angle", action="store_true")
    ap.add_argument("--no_plot", action="store_true")
    args = ap.parse_args()

    df = pd.read_csv(args.csv, encoding="utf-8-sig")
    need = {"ref_deg", "sys_deg"} | set(args.group)
    miss = need - set(df.columns)
    if miss:
        raise SystemExit(f"Thieu cot: {miss}")
    df = df.dropna(subset=["ref_deg", "sys_deg"]).copy()
    if df.empty:
        raise SystemExit("Chua co dong nao co du ca ref_deg va sys_deg - hay dien so lieu truoc.")
    if args.sys_is_included_angle:
        df["sys_deg"] = 180.0 - df["sys_deg"]
    for c in args.group:
        df[c] = df[c].fillna("-").astype(str)

    os.makedirs(args.out_dir, exist_ok=True)
    summ = df.groupby(args.group).apply(summarize, include_groups=False).reset_index()
    summ.round(3).to_csv(os.path.join(args.out_dir, "tong_hop_sai_so.csv"), index=False, encoding="utf-8-sig")

    if "target_deg" in df.columns and df["target_deg"].notna().any():
        t = df.dropna(subset=["target_deg"]).copy()
        t["err"] = t["sys_deg"] - t["ref_deg"]
        by_t = t.groupby(args.group + ["target_deg"]).agg(
            n=("err", "size"),
            ref_mean=("ref_deg", "mean"),
            sys_mean=("sys_deg", "mean"),
            sys_sd=("sys_deg", "std"),
            ME=("err", "mean"),
            MAE=("err", lambda e: np.abs(e).mean()),
        ).reset_index()
        by_t.round(3).to_csv(os.path.join(args.out_dir, "theo_goc_muc_tieu.csv"), index=False, encoding="utf-8-sig")

    if not args.no_plot:
        for key, g in df.groupby(args.group):
            if len(g) < 3:
                continue
            key = key if isinstance(key, tuple) else (key,)
            name = "_".join(str(k) for k in key).replace("/", "-").replace(" ", "")
            bland_altman_png(g, " | ".join(map(str, key)), os.path.join(args.out_dir, f"bland_altman_{name}.png"))

    pd.set_option("display.width", 200)
    cols = args.group + ["n", "ME_bias_deg", "MAE_deg", "RMSE_deg", "LoA_low_deg", "LoA_high_deg", "ICC2_1_absolute"]
    print(summ[cols].round(3).to_string(index=False))
    print("\nDa luu vao thu muc:", args.out_dir)


if __name__ == "__main__":
    main()
