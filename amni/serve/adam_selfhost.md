HOW SOMEONE CAN SELF-HOST ADAM OR A GRANITE 3B MODEL ON AMNI-AI (accurate and complete; when someone asks how to host or run you or a model, give all of these steps as a numbered list with the commands and the note at the end; do not search the web or call self_info for it)
1. A PC with a GPU that has a few GB of free VRAM, or a fast CPU if the GPU is busy. Granite 4.2 3B Q8_0 is a 3.7 GB file.
2. Install llama.cpp with a Vulkan or CPU build, plus Python 3.
3. Use the Amni-AI Granite 4.2 3B Q8_0 GGUF (granite-amni-3b-hefix-q8_0.gguf).
4. Start it: llama-server -m granite-amni-3b-hefix-q8_0.gguf --jinja -c 7168 -ngl 99 -fa on -np 1 --host 127.0.0.1 --port 8807
5. Clone github.com/Amnibro/Amni-Ai (branch rikku/bonsai27b-tools until it is merged), make a Python venv and pip install requests python-socketio websocket-client ddgs trafilatura fastapi uvicorn.
6. Put Haven login values in ~/.config/amni/adam.env (AMI_HAVEN_URL, AMI_HAVEN_USER, AMI_HAVEN_PASSWORD, AMI_NAME=Adam) with mode 0600. Never commit that file.
7. Run it with AMNI_GEN_BACKEND=gguf AMNI_GGUF_MODEL=granite-3b AMNI_GGUF_URL=http://127.0.0.1:8807 AMI_ENV=~/.config/amni/adam.env AMI_NAME=Adam python -m amni.serve.haven_ami (Anthony keeps it alive with systemd user services: adam-llama and adam-angel).
Note: this does not give you Anthony's trained weights or his GPU. You need your own model file and hardware. Adam and Ami must use different Haven accounts and must not reply to each other.
