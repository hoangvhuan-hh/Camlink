#!/bin/bash
# Cam giả. Phim dựng SẴN rồi phát lại nguyên luồng (không mã hoá lúc chạy) để không giành CPU với điện thoại ảo.
# cam : nửa phải là ảnh xe buýt + người ĐỨNG YÊN (ảnh mẫu công khai của bộ ultralytics), nửa trái có ô chạy để video luôn chuyển động.
# cam2: xe buýt (cắt từ cùng ảnh) CHẠY ngang 0,2 bề ngang/giây, vạch hồng giữa xe = mốc thật để đo khung có chạy cùng xe không.
set -e
mkdir -p /tmp/cam && cd /tmp/cam
curl -sSL -o bus.jpg https://raw.githubusercontent.com/ultralytics/ultralytics/main/ultralytics/assets/bus.jpg
A=$(uname -m | sed "s/x86_64/amd64/;s/aarch64/arm64v8/"); curl -sSL https://github.com/bluenviron/mediamtx/releases/download/v1.9.3/mediamtx_v1.9.3_linux_$A.tar.gz | tar xz
ffmpeg -v error -y -f lavfi -i "color=c=0x707478:s=1280x720:r=15" -loop 1 -framerate 15 -i bus.jpg -f lavfi -i "testsrc=s=120x120:r=15" \
  -filter_complex "[1]scale=540:720[b];[0][b]overlay=720:0[v];[v][2]overlay=x='mod(t*60,560)':y=300" \
  -t 56 -c:v libx264 -preset veryfast -bf 0 -g 15 -pix_fmt yuv420p cam.mp4
ffmpeg -v error -y -f lavfi -i "color=c=0x303438:s=1280x720:r=25" -loop 1 -framerate 25 -i bus.jpg \
  -filter_complex "[1]crop=810:540:0:220,scale=480:320,drawbox=x=236:y=0:w=8:h=320:color=0xFF00FF:t=fill[b];[0][b]overlay=x='mod(t*256,1760)-480':y=250" \
  -t 55 -s 640x360 -c:v libx264 -preset veryfast -bf 0 -g 25 -pix_fmt yuv420p cam2.mp4
# cam2p: luồng PHỤ của cam2, cỡ 704x576 bị bóp ngang như cam an ninh thật
ffmpeg -v error -y -i cam2.mp4 -vf "scale=704:576,setsar=1" -c:v libx264 -preset veryfast -bf 0 -g 25 -pix_fmt yuv420p cam2p.mp4
nohup ./mediamtx > mediamtx.log 2>&1 &
sleep 2
for c in cam cam2 cam2p; do nohup ffmpeg -nostdin -re -stream_loop -1 -i $c.mp4 -c copy -f rtsp -rtsp_transport tcp rtsp://127.0.0.1:8554/$c > $c.log 2>&1 & done
nohup python3 -m http.server 8080 > /dev/null 2>&1 &
sleep 5; for c in cam cam2 cam2p; do tail -n 1 $c.log; done
