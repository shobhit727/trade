"""Kronos released weights, authors' generation settings (T=1.0, top_p=0.9), with a KV cache. Usage: fc_kronos.py task model L samples [verify]
The cache changes speed only: same weights, same maths (verified by greedy equality against the authors' auto_regressive_inference)."""
import sys, time, math, numpy as np, pandas as pd, torch, torch.nn.functional as F
from common import *
sys.path.insert(0, str(M / "kronos_repo"))
from model.kronos import Kronos, KronosTokenizer, sample_from_logits, auto_regressive_inference, calc_time_stamps
torch.set_num_threads(2); torch.manual_seed(1)
def load_model(name):
    tok = KronosTokenizer.from_pretrained(str(M / ("Kronos-Tokenizer-" + ("2k" if name == "mini" else "base")))).eval()
    return tok, Kronos.from_pretrained(str(M / f"Kronos-{name}")).eval()
def rope(x, rot, pos):                                    # x: (B,H,T,D); pos: LongTensor T
    inv = rot.inv_freq; f = pos.float()[:, None] * inv[None]; e = torch.cat((f, f), -1); c, s = e.cos(), e.sin()
    a, b = x.chunk(2, -1); return x * c + torch.cat((-b, a), -1) * s
def split(x, h): B, T, D = x.shape; return x.view(B, T, h, D // h).transpose(1, 2)
def merge(x): B, H, T, d = x.shape; return x.transpose(1, 2).reshape(B, T, H * d)
def embed(m, s1, s2, stamp): return m.embedding([s1, s2]) + m.time_emb(stamp)
@torch.no_grad()
def forecast(tok, m, x, xs, ys, h, S, T=1.0, top_p=0.9, top_k=0):
    """x (n,L,6) normalised; returns (n,S,h,6) normalised"""
    n, L, _ = x.shape; N = L + h; assert N <= 512
    t1, t2 = tok.encode(x, half=True)
    stamp = torch.cat([xs, ys[:, :h]], 1)
    z = embed(m, t1, t2, stamp[:, :L]); pos = torch.arange(N); cache = []
    for blk in m.transformer:
        a = blk.self_attn; u = blk.norm1(z)
        q, k, v = (split(p(u), a.n_heads) for p in (a.q_proj, a.k_proj, a.v_proj))
        q, k = rope(q, a.rotary, pos[:L]), rope(k, a.rotary, pos[:L])
        z = z + a.out_proj(merge(F.scaled_dot_product_attention(q, k, v, is_causal=True)))
        z = z + blk.ffn(blk.norm2(z))
        K = k.new_zeros(n * S, k.shape[1], N, k.shape[3]); V = K.clone(); K[:, :, :L] = k.repeat_interleave(S, 0); V[:, :, :L] = v.repeat_interleave(S, 0); cache.append((K, V))
    ctx = m.norm(z)                                       # (n,L,d)
    ca = m.dep_layer.cross_attn; ck = split(ca.k_proj(ctx), ca.n_heads); cv = split(ca.v_proj(ctx), ca.n_heads); ck = rope(ck, ca.rotary, pos[:L])
    CK = ck.new_zeros(n * S, ck.shape[1], N, ck.shape[3]); CV = CK.clone(); CK[:, :, :L] = ck.repeat_interleave(S, 0); CV[:, :, :L] = cv.repeat_interleave(S, 0)
    last = ctx[:, -1:].repeat_interleave(S, 0); stamp = stamp.repeat_interleave(S, 0)
    g1 = t1.new_empty(n * S, h); g2 = t2.new_empty(n * S, h)
    for i in range(h):
        s1 = sample_from_logits(m.head(last)[:, -1], temperature=T, top_k=top_k, top_p=top_p)
        sib = m.embedding.emb_s1(s1); q = split(ca.q_proj(sib), ca.n_heads); q = rope(q, ca.rotary, pos[:1])
        att = F.scaled_dot_product_attention(q, CK[:, :, :L + i], CV[:, :, :L + i])
        x2 = m.dep_layer.norm(last + ca.out_proj(merge(att)))
        s2 = sample_from_logits(m.head.cond_forward(x2)[:, -1], temperature=T, top_k=top_k, top_p=top_p)
        g1[:, i], g2[:, i] = s1[:, 0], s2[:, 0]
        if i == h - 1: break
        j = L + i; z = embed(m, s1, s2, stamp[:, j:j + 1])
        for blk, (K, V) in zip(m.transformer, cache):
            a = blk.self_attn; u = blk.norm1(z)
            q, k, v = (split(p(u), a.n_heads) for p in (a.q_proj, a.k_proj, a.v_proj))
            K[:, :, j:j + 1] = rope(k, a.rotary, pos[j:j + 1]); V[:, :, j:j + 1] = v
            z = z + a.out_proj(merge(F.scaled_dot_product_attention(rope(q, a.rotary, pos[j:j + 1]), K[:, :, :j + 1], V[:, :, :j + 1])))
            z = z + blk.ffn(blk.norm2(z))
        last = m.norm(z)
        k = rope(split(ca.k_proj(last), ca.n_heads), ca.rotary, pos[j:j + 1]); CK[:, :, j:j + 1] = k; CV[:, :, j:j + 1] = split(ca.v_proj(last), ca.n_heads)
    f1 = torch.cat([t1.repeat_interleave(S, 0), g1], 1); f2 = torch.cat([t2.repeat_interleave(S, 0), g2], 1)
    out = torch.cat([tok.decode([f1[i:i + 64], f2[i:i + 64]], half=True)[:, -h:] for i in range(0, n * S, 64)])
    return out.reshape(n, S, h, 6)
def run(tok, m, X, ST, FT, h, S, **kw):
    """raw windows -> (n,S,h,4) prices; normalisation uses the window only (authors' code)"""
    stm = lambda i: np.stack([calc_time_stamps(pd.Series(t)).values for t in i]).astype("float32")
    X = X.astype("float32"); mu, sd = X.mean(1, keepdims=True), X.std(1, keepdims=True)
    x = torch.from_numpy(np.clip((X - mu) / (sd + 1e-5), -5, 5)); xs, ys = torch.from_numpy(stm(ST)), torch.from_numpy(stm(FT))
    out = np.concatenate([forecast(tok, m, x[i:i + 24], xs[i:i + 24], ys[i:i + 24], h, S, **kw).numpy() for i in range(0, len(X), 24)])
    return (out * (sd[:, None] + 1e-5) + mu[:, None])[..., :4].astype("float32")
if __name__ == "__main__":
    task, name, L, S = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); tok, m = load_model(name)
    if task == "verify":
        names, X, ST, FT = nse_windows(nse_dates()[0], L); X, ST, FT = X[:4], ST[:4], FT[:4]
        stm = lambda i: torch.from_numpy(np.stack([calc_time_stamps(pd.Series(t)).values for t in i]).astype("float32"))
        X = X.astype("float32"); x = torch.from_numpy(np.clip((X - X.mean(1, keepdims=True)) / (X.std(1, keepdims=True) + 1e-5), -5, 5))
        a = auto_regressive_inference(tok, m, x, stm(ST), stm(FT)[:, :6], 512, 6, 5, 1.0, 1, 1.0, 1)
        b = forecast(tok, m, x, stm(ST), stm(FT), 6, 1, top_k=1, top_p=1.0).numpy()[:, 0]
        print("verify max abs diff (normalised units)", np.abs(a[:, -6:] - b).max(), "spread", a[:, -6:].std()); sys.exit()
    dates = nse_dates() if task == "nse" else crypto_dates() if task == "crypto" else niftyd_dates() if task == "niftyd" else nifty_days(); t0 = time.time(); step = int(sys.argv[6]) if len(sys.argv) > 6 else 1
    for n, d in list(enumerate(dates))[::step]:
        f = FC / f"k_{name}_{task}_{L}_{S}_{d:%Y%m%d}.npz"
        if f.exists(): continue
        if task == "nse":
            h = 20 if n % 4 == 0 else 5; names, X, ST, FT = nse_windows(d, L)
        elif task == "crypto":
            h = 72; names, X, ST, FT = crypto_windows(d, L)
        elif task == "niftyd":
            h = 5; X, st, ft = niftyd_window(d, L); names, X, ST, FT = ["NIFTY"], X[None], [st], [ft]
        else:
            k = int(sys.argv[5]) if len(sys.argv) > 5 else 4; h = 25 - k; X, st, ft = nifty_window(d, L, k); names, X, ST, FT = ["NIFTY"], X[None], [st], [ft]
        p = run(tok, m, X, ST, FT, h, S)
        np.savez_compressed(f, names=np.array(names), p=p, last=X[:, -1, 3])
        if n % 5 == 0 or step > 1: print(task, n, len(dates), f"{d:%F}", len(names), h, int(time.time() - t0), "s", flush=True)
    print("done", task, int(time.time() - t0), "s")
