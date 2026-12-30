#!/bin/bash
# Cài server canh cam lên Ubuntu 24.04+ (Oracle, máy thuê, máy riêng). Chạy lại = cập nhật, giữ nguyên dữ liệu.
#   CAMLINK_KHOA=<khoá app tạo ra> bash caidat.sh
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Chạy bằng quyền root (sudo)"; exit 1; }
CONG="${CAMLINK_CONG:-8443}"; DICH=/opt/camlink; CH=/etc/camlink-cam.env
MODEL=https://raw.githubusercontent.com/google-coral/test_data/master/efficientdet_lite2_448_ptq.tflite
MODEL_SHA=bc30295c5e1436cdd675f63e4f56e4f5110fc0a2057087d9385e06bc95900116
BIEN_TIM=https://github.com/ankandrew/open-image-models/releases/download/assets/yolo-v9-t-384-license-plates-end2end.onnx
BIEN_CHU=https://github.com/ankandrew/cnn-ocr-lp/releases/download/arg-plates
if [ -z "${CAMLINK_KHOA:-}" ] && [ -f $CH ]; then CAMLINK_KHOA=$(sed -n 's/^CAMLINK_KHOA=//p' $CH); fi
[[ "${CAMLINK_KHOA:-}" =~ ^[A-Za-z0-9_-]{20,100}$ ]] || { echo "Thiếu CAMLINK_KHOA (app CamLink tạo ra)"; exit 1; }
export DEBIAN_FRONTEND=noninteractive
for i in 1 2 3 4 5; do apt-get -o DPkg::Lock::Timeout=300 update -qq && apt-get -o DPkg::Lock::Timeout=300 install -y -qq ffmpeg python3-venv curl ca-certificates && break; [ $i = 5 ] && exit 1; sleep 20; done
python3 -c "import sys; sys.exit(sys.version_info < (3, 12))" || { echo "Cần Ubuntu 24.04 trở lên"; exit 1; }
TAM=$(mktemp -d); trap 'rm -rf "$TAM"' EXIT
if [ -n "${CAMLINK_NGUON:-}" ]; then cp -r "$CAMLINK_NGUON/." "$TAM/"; else curl -fsSL "https://codeload.github.com/hoangvhuan-hh/camlink/tar.gz/refs/heads/${CAMLINK_NHANH:-main}" | tar xz --strip 1 -C "$TAM"; fi
mkdir -p $DICH/app/src/main/python $DICH/maychu_cam
cp "$TAM"/app/src/main/python/camlink_{ai,viec,server,bienso}.py $DICH/app/src/main/python/
cp "$TAM"/maychu_cam/{maychu.py,nhan.txt,yeucau.txt} $DICH/maychu_cam/
if ! echo "$MODEL_SHA  $DICH/maychu_cam/model.tflite" | sha256sum -c --status 2>/dev/null; then
  curl -fsSL -o "$TAM/model" "$MODEL"; echo "$MODEL_SHA  $TAM/model" | sha256sum -c --status || { echo "Model tải về không đúng bản"; exit 1; }
  cp "$TAM/model" $DICH/maychu_cam/model.tflite
fi
# Đọc biển số (2.42.0): 2 model ONNX giấy phép MIT, kiểm đúng bản rồi mới dùng
mkdir -p $DICH/maychu_cam/bien
tai_bien() { # tên file · mã kiểm · địa chỉ
  echo "$2  $DICH/maychu_cam/bien/$1" | sha256sum -c --status 2>/dev/null && return 0
  curl -fsSL -o "$TAM/$1" "$3"; echo "$2  $TAM/$1" | sha256sum -c --status || { echo "Model đọc biển số ($1) tải về không đúng bản"; exit 1; }
  cp "$TAM/$1" $DICH/maychu_cam/bien/$1
}
tai_bien tim.onnx 888397b96d761c89db40bc9c305838e8652660f5e282c2cadebbe8d2951a77a8 "$BIEN_TIM"
tai_bien chu.onnx 384bbbd2cea3ef54761d3df70822ef3a349ee1a112aeafddbe0e3ba06bc6e47b "$BIEN_CHU/cct_s_v2_global.onnx"
tai_bien chu.yaml 0335c74a305173bb6f393efed0fde03cadeaa0b649ed8e19f431016d8232d0a6 "$BIEN_CHU/cct_s_v2_global_plate_config.yaml"
[ -d $DICH/venv ] || python3 -m venv $DICH/venv
$DICH/venv/bin/pip install -q --disable-pip-version-check -r $DICH/maychu_cam/yeucau.txt
id camlink-cam >/dev/null 2>&1 || useradd --system --home /var/lib/camlink-cam --shell /usr/sbin/nologin camlink-cam
chmod -R a+rX $DICH
KQ=$(cd /tmp && $DICH/venv/bin/python -c "import sys; sys.path.insert(0, '$DICH/maychu_cam'); import maychu; print(maychu.tu_kiem_bien())" 2>&1 | tail -1)
[ "$KQ" = "['59F23478']" ] && echo "Đọc biển số: máy đọc chạy đúng trên server này" || { echo "Đọc biển số KHÔNG chạy được trên server này ($KQ) — server vẫn canh cam, chỉ thiếu phần biển số"; [ -z "${CAMLINK_BAT_BUOC_BIEN:-}" ] || exit 1; }
(umask 077; printf 'CAMLINK_KHOA=%s\nCAMLINK_CONG=%s\nCAMLINK_DU_LIEU=/var/lib/camlink-cam\nTZ=Asia/Ho_Chi_Minh\n' "$CAMLINK_KHOA" "$CONG" > $CH)
cat > /etc/systemd/system/camlink-cam.service <<S
[Unit]
Description=CamLink - server canh cam 24/7
After=network-online.target
Wants=network-online.target
[Service]
User=camlink-cam
EnvironmentFile=$CH
ExecStart=$DICH/venv/bin/python $DICH/maychu_cam/maychu.py
StateDirectory=camlink-cam
StateDirectoryMode=0700
Restart=always
RestartSec=5
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
[Install]
WantedBy=multi-user.target
S
# Máy Oracle có sẵn tường lửa trong máy chỉ mở cổng 22
if command -v iptables >/dev/null && ! iptables -C INPUT -p tcp --dport "$CONG" -j ACCEPT 2>/dev/null; then
  iptables -I INPUT -p tcp --dport "$CONG" -j ACCEPT || true
  [ -d /etc/iptables ] && iptables-save > /etc/iptables/rules.v4 || true
fi
systemctl daemon-reload; systemctl enable -q camlink-cam; systemctl restart camlink-cam
for i in $(seq 60); do curl -ks --max-time 3 "https://127.0.0.1:$CONG/chao?n=x" | grep -q '"k"' && { echo "XONG: server canh cam đang chạy ở cổng $CONG"; exit 0; }; sleep 2; done
journalctl -u camlink-cam -n 40 --no-pager; echo "Server chưa chạy được"; exit 1
