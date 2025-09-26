import os
import time
import requests
import pymysql
import subprocess
from urllib.parse import urlparse
from sonic import Sonic

# 写死参数（你可自行编辑）
MIN_RESOLUTION = 512
INFERENCE_STEPS = 30
DYNAMIC_SCALE = 1.0
KEEP_RESOLUTION = True
CROP = False
EXPAND_RATIO = 0.5

pipe = Sonic(0)

# MySQL连接参数
MYSQL_CONFIG = {
    'host': '47.100.99.167',
    'port': 13307,
    'user': 'root',
    'password': 'root',
    'database': 'video',
    'charset': 'utf8mb4'
}

UPLOAD_URL = "https://scrm.api.bizcloud.biz/v1/document/view/uploadDocument"

def get_tasks(conn):
    with conn.cursor() as cursor:
        cursor.execute("SELECT id, img_url, song_url FROM cog_sonic_task WHERE status='INIT'")
        return cursor.fetchall()

def update_task(conn, task_id, video_url):
    with conn.cursor() as cursor:
        cursor.execute(
            "UPDATE cog_sonic_task SET video_url=%s, status='DONE', update_time=NOW() WHERE id=%s",
            (video_url, task_id)
        )
    conn.commit()

def upload_video(file_path):
    with open(file_path, 'rb') as f:
        files = {'file': f}
        resp = requests.post(UPLOAD_URL, files=files)
        resp.raise_for_status()
        data = resp.json()
        # 兼容接口返回结构
        return data.get('data', {}).get('accessUrl')

def get_file_extension(url):
    path = urlparse(url).path
    ext = os.path.splitext(path)[1]
    return ext if ext else ''

def download_file(url, local_path):
    ext = get_file_extension(url)
    if not local_path.endswith(ext):
        local_path += ext
    resp = requests.get(url, stream=True)
    resp.raise_for_status()
    with open(local_path, 'wb') as f:
        for chunk in resp.iter_content(chunk_size=8192):
            f.write(chunk)
    return local_path

def extract_audio_from_video(video_path, audio_path):
    # 使用ffmpeg提取音频
    cmd = [
        'ffmpeg', '-y', '-i', video_path,
        '-vn', '-acodec', 'mp3', audio_path
    ]
    subprocess.run(cmd, check=True)
    return audio_path

def main_loop():
    conn = pymysql.connect(**MYSQL_CONFIG)
    try:
        while True:
            tasks = get_tasks(conn)
            print(tasks)
            if not tasks:
                time.sleep(60)
                continue
            for task in tasks:
                task_id, img_url, song_url = task
                output_path = f'./output/{task_id}.mp4'
                os.makedirs(os.path.dirname(output_path), exist_ok=True)
                # 下载图片到本地，保留后缀
                local_img_base = f'./output/{task_id}_img'
                local_img = download_file(img_url, local_img_base)
                # 下载song_url视频到本地
                local_song_video_base = f'./output/{task_id}_song_video'
                local_song_video = download_file(song_url, local_song_video_base)
                # 提取音频
                local_song_audio = f'./output/{task_id}_song_audio.mp3'
                extract_audio_from_video(local_song_video, local_song_audio)
                face_info = pipe.preprocess(local_img, expand_ratio=EXPAND_RATIO)
                if face_info['face_num'] >= 0:
                    img_path = local_img
                    if CROP:
                        crop_image_path = local_img + '.crop.png'
                        pipe.crop_image(local_img, crop_image_path, face_info['crop_bbox'])
                        img_path = crop_image_path
                    pipe.process(
                        img_path, local_song_audio, output_path,
                        min_resolution=MIN_RESOLUTION,
                        inference_steps=INFERENCE_STEPS,
                        dynamic_scale=DYNAMIC_SCALE,
                        keep_resolution=KEEP_RESOLUTION
                    )
                    # 上传视频
                    video_url = upload_video(output_path)
                    print("上传视频完成")
                    print(video_url)
                    # 更新数据库
                    update_task(conn, task_id, video_url)
    finally:
        conn.close()

if __name__ == "__main__":
    main_loop()
