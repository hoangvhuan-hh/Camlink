#!/usr/bin/env python3
# Máy chủ AI (maychu_ai/worker.js): bước hợp lệ được chuyển về app; bước nguy hiểm (reboot…) bị đổi thành "bo"; sai mã app → 403.
# Không gọi Anthropic thật: fetch được thay bằng hàm giả trong Node.
import os, shutil, subprocess, sys, tempfile
GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if not shutil.which("node"):
    print("✖ thiếu node — không thử được máy chủ AI"); sys.exit(1)
js = r'''
const w = (await import(process.argv[2])).default; let hong = 0;
const thu = async (tra) => { globalThis.fetch = async () => new Response(JSON.stringify({content:[{type:"text",text:tra}]}));
  const r = await w.fetch(new Request("https://x/?k=a",{method:"POST",body:JSON.stringify({trang:"<form>",cho_giu:["{user}"]})}),{ANTHROPIC_API_KEY:"x",MA_APP:"a"}); return r.json(); };
const kt = (ten, dk) => { console.log((dk ? "✓ " : "✖ ") + ten); if (!dk) hong++; };
kt("A1 bước đăng nhập hợp lệ đi qua", (await thu('{"lam":"post","duong":"/login.cgi","du_lieu":{"u":"{user}","p":"{pw}"},"muc":"dang_nhap"}')).lam === "post");
kt("A2 bước khởi động lại bị chặn", (await thu('{"lam":"get","duong":"/reboot.cgi"}')).lam === "bo");
kt("A3 khoá lạ trong bước bị chặn", (await thu('{"lam":"get","duong":"/a","js":"x"}')).lam === "bo");
kt("A4 xong + chỗ đọc lại đi qua", (await thu('{"lam":"xong","doc_nat":{"duong":"/nat.html"}}')).lam === "xong");
kt("A5 trả chữ rác → bo", (await thu('không biết')).lam === "bo");
const r = await w.fetch(new Request("https://x/?k=sai",{method:"POST",body:"{}"}),{MA_APP:"a"}); kt("A6 sai mã app → 403", r.status === 403);
process.exit(hong ? 1 : 0);
'''
with tempfile.TemporaryDirectory() as t:
    f = os.path.join(t, "t.mjs"); open(f, "w", encoding="utf-8").write(js)
    r = subprocess.run(["node", f, "file://" + os.path.join(GOC, "maychu_ai", "worker.js")])
print("✓ máy chủ AI: đạt" if r.returncode == 0 else "✖ máy chủ AI: hỏng"); sys.exit(r.returncode)
