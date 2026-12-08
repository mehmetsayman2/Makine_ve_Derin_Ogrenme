"""Model eğitimi.

Kullanım:
    python -m src.train --model simple_cnn      --epochs 20 --lr 1e-3
    python -m src.train --model efficientnet_b0 --epochs 10 --lr 5e-4

- Optimizer: AdamW (weight decay 1e-4)
- LR planı: 1 epoch lineer ısınma (warmup) + cosine azalma
- Loss: CrossEntropy (label smoothing 0.1)
- Karışık hassasiyet (bfloat16 autocast) ile GPU'da hızlı eğitim
- En iyi model validation macro-F1'e göre kaydedilir; 4 epoch iyileşme yoksa erken durdurma
"""
import argparse
import json
import math
import time

import numpy as np
import torch
import torch.nn as nn
from sklearn.metrics import f1_score

from src.config import ARTIFACTS, CHECKPOINTS, SEED
from src.data import make_loaders
from src.models import build_model, count_params


def set_seed(seed):
    torch.manual_seed(seed)
    np.random.seed(seed)


@torch.no_grad()
def predict(model, loader, device):
    model.eval()
    logits, ys = [], []
    for x, y in loader:
        with torch.autocast("cuda", dtype=torch.bfloat16):
            out = model(x.to(device, non_blocking=True).to(memory_format=torch.channels_last))
        logits.append(out.float().cpu())
        ys.append(y)
    return torch.cat(logits), torch.cat(ys)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True, choices=["simple_cnn", "efficientnet_b0"])
    ap.add_argument("--epochs", type=int, default=10)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--wd", type=float, default=1e-4)
    ap.add_argument("--patience", type=int, default=4)
    ap.add_argument("--workers", type=int, default=4)
    args = ap.parse_args()

    set_seed(SEED)
    device = "cuda"
    torch.backends.cudnn.benchmark = True
    loaders, classes, _ = make_loaders(args.batch, args.workers)

    model = build_model(args.model, len(classes)).to(device).to(memory_format=torch.channels_last)
    total, trainable = count_params(model)
    print(f"{args.model}: {total:,} parametre ({trainable:,} eğitilebilir)")

    criterion = nn.CrossEntropyLoss(label_smoothing=0.1)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=args.wd)
    steps_per_epoch = len(loaders["train"])
    total_steps, warm = args.epochs * steps_per_epoch, steps_per_epoch
    sched = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda s: (s + 1) / warm if s < warm else 0.5 * (1 + math.cos(math.pi * (s - warm) / (total_steps - warm))))

    CHECKPOINTS.mkdir(parents=True, exist_ok=True)
    ckpt = CHECKPOINTS / f"{args.model}.pt"
    history, best_f1, bad = [], -1.0, 0
    for epoch in range(1, args.epochs + 1):
        model.train()
        t0, run_loss, correct, seen = time.time(), 0.0, 0, 0
        for x, y in loaders["train"]:
            x = x.to(device, non_blocking=True).to(memory_format=torch.channels_last)
            y = y.to(device, non_blocking=True)
            with torch.autocast("cuda", dtype=torch.bfloat16):
                out = model(x)
                loss = criterion(out, y)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            opt.step()
            sched.step()
            run_loss += loss.item() * len(y)
            correct += (out.argmax(1) == y).sum().item()
            seen += len(y)

        logits, yv = predict(model, loaders["val"], device)
        val_loss = criterion(logits, yv).item()
        pv = logits.argmax(1)
        val_acc = (pv == yv).float().mean().item()
        val_f1 = f1_score(yv, pv, average="macro")
        rec = dict(epoch=epoch, train_loss=run_loss / seen, train_acc=correct / seen, val_loss=val_loss,
                   val_acc=val_acc, val_f1=val_f1, lr=opt.param_groups[0]["lr"], sec=time.time() - t0)
        history.append(rec)
        print(" ".join(f"{k}={v:.4f}" if isinstance(v, float) else f"{k}={v}" for k, v in rec.items()), flush=True)

        if val_f1 > best_f1:
            best_f1, bad = val_f1, 0
            torch.save(model.state_dict(), ckpt)
        else:
            bad += 1
            if bad >= args.patience:
                print(f"erken durdurma: {args.patience} epoch boyunca iyileşme yok")
                break

    meta = {**vars(args), "params": total, "epochs_run": len(history), "best_val_f1": best_f1,
            "best_epoch": int(np.argmax([h["val_f1"] for h in history]) + 1),
            "train_minutes": sum(h["sec"] for h in history) / 60}
    (ARTIFACTS / f"history_{args.model}.json").write_text(json.dumps(dict(meta=meta, history=history), indent=1),
                                                          encoding="utf-8")
    print(json.dumps(meta, indent=1))


if __name__ == "__main__":
    main()
