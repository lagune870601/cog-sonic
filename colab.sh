! git clone https://gitee.com/myballcc/cog-sonic.git
! cd cog-sonic && pip install -r requirements.txt
! huggingface-cli download LeonJoe13/Sonic --local-dir checkpoints
! huggingface-cli download stabilityai/stable-video-diffusion-img2vid-xt --local-dir checkpoints/stable-video-diffusion-img2vid-xt
! huggingface-cli download openai/whisper-tiny --local-dir checkpoints/whisper-tiny
! mv checkpoints/ cog-sonic/checkpoints