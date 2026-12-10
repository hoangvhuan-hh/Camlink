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
// ---- 2.19.0 kho nhận mẫu (KV giả trong bộ nhớ)
const kho = new Map(); const KV = { put: async (k, v, o) => kho.set(k, { v, m: o.metadata }), get: async (k) => (kho.get(k) || {}).v || null,
  list: async () => ({ keys: [...kho.entries()].map(([name, x]) => ({ name, metadata: x.m })) }) };
const env2 = { MA_APP: "a", MA_QUAN_TRI: "q", KHO_MAU: KV };
const zip = new Uint8Array([0x50, 0x4b, 3, 4, 9, 9, 9]);
let r7 = await w.fetch(new Request("https://x/mau?k=a", { method: "POST", body: zip, headers: { "x-ten": "camlink_mau_1.zip", "x-phien-ban": "2.19.0" } }), env2); const j7 = await r7.json();
kt("A7 app gửi mẫu zip → nhận mã số, kho có 1 mẫu", r7.status === 200 && !!j7.ma && kho.size === 1);
kt("A8 sai mã app → 403, không lưu", (await w.fetch(new Request("https://x/mau?k=sai", { method: "POST", body: zip }), env2)).status === 403 && kho.size === 1);
kt("A9 thân không phải zip → 400, không lưu", (await w.fetch(new Request("https://x/mau?k=a", { method: "POST", body: "xin chao day khong phai zip" }), env2)).status === 400 && kho.size === 1);
kt("A10 xem danh sách cần mã quản trị (mã app không xem được)", (await w.fetch(new Request("https://x/mau/ds?k=a"), env2)).status === 403);
const ds = await (await w.fetch(new Request("https://x/mau/ds?k=q"), env2)).json();
kt("A11 quản trị thấy danh sách có tên file + phiên bản", ds.length === 1 && ds[0].ma === j7.ma && ds[0].ten === "camlink_mau_1.zip" && ds[0].phien_ban === "2.19.0");
const tai = new Uint8Array(await (await w.fetch(new Request("https://x/mau/tai?k=q&ma=" + j7.ma), env2)).arrayBuffer());
kt("A12 quản trị tải lại đúng file đã gửi", tai.length === 7 && tai[0] === 0x50);
kt("A13 chưa gắn kho → 503 (app giữ hàng chờ)", (await w.fetch(new Request("https://x/mau?k=a", { method: "POST", body: zip }), { MA_APP: "a" })).status === 503);
process.exit(hong ? 1 : 0);
'''
with tempfile.TemporaryDirectory() as t:
    f = os.path.join(t, "t.mjs"); open(f, "w", encoding="utf-8").write(js)
    r = subprocess.run(["node", f, "file://" + os.path.join(GOC, "maychu_ai", "worker.js")])
print("✓ máy chủ AI: đạt" if r.returncode == 0 else "✖ máy chủ AI: hỏng"); sys.exit(r.returncode)
