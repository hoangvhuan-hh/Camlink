#!/bin/bash
# Cam giả: nửa phải là ảnh xe buýt + người ĐỨNG YÊN (ảnh mẫu công khai của bộ ultralytics), nửa trái có ô chạy + đồng hồ để video luôn chuyển động.
set -e
mkdir -p /tmp/cam && cd /tmp/cam
curl -sSL -o bus.jpg https://raw.githubusercontent.com/ultralytics/ultralytics/main/ultralytics/assets/bus.jpg
curl -sSL https://github.com/bluenviron/mediamtx/releases/download/v1.9.3/mediamtx_v1.9.3_linux_amd64.tar.gz | tar xz
nohup ./mediamtx > mediamtx.log 2>&1 &
sleep 2
nohup ffmpeg -nostdin -re -f lavfi -i "color=c=0x707478:s=1280x720:r=15" -loop 1 -framerate 15 -i bus.jpg -f lavfi -i "testsrc=s=120x120:r=15" \
  -filter_complex "[1]scale=540:720[b];[0][b]overlay=720:0[v];[v][2]overlay=x='mod(t*60,560)':y=300" \
  -c:v libx264 -preset ultrafast -tune zerolatency -g 15 -pix_fmt yuv420p -f rtsp -rtsp_transport tcp rtsp://127.0.0.1:8554/cam > ffmpeg.log 2>&1 &
# Cam 2: xe buýt (cắt từ cùng ảnh) CHẠY ngang 0,2 bề ngang/giây, vạch hồng giữa xe = mốc thật để đo khung có chạy cùng xe không
nohup ffmpeg -nostdin -re -f lavfi -i "color=c=0x303438:s=1280x720:r=25" -loop 1 -framerate 25 -i bus.jpg \
  -filter_complex "[1]crop=810:540:0:220,scale=480:320,drawbox=x=236:y=0:w=8:h=320:color=0xFF00FF:t=fill[b];[0][b]overlay=x='mod(t*256,1760)-480':y=250" \
  -c:v libx264 -preset ultrafast -tune zerolatency -g 25 -pix_fmt yuv420p -f rtsp -rtsp_transport tcp rtsp://127.0.0.1:8554/cam2 > ffmpeg2.log 2>&1 &
nohup python3 -m http.server 8080 > /dev/null 2>&1 &
sleep 5; tail -2 ffmpeg.log
