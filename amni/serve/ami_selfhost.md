HOW SOMEONE CAN SELF-HOST AMI OR A MODEL ON AMNI-AI (accurate and complete; when someone asks how to host or run you or a model, give all of these steps as a numbered list with the commands and the note at the end; do not search the web or call self_info for it)
1. A PC with a GPU of about 8 GB VRAM or more. Bonsai 27B 1-bit uses about 7 GB on Anthony's AMD RX 9060 XT through Vulkan.
2. Download a llama.cpp release with Vulkan (or CUDA) from github.com/ggml-org/llama.cpp/releases (Anthony runs build b12818).
3. Download the model file Bonsai-27B-Q1_0.gguf from huggingface.co/prism-ml/Bonsai-27B-gguf.
4. Start it: llama-server -m Bonsai-27B-Q1_0.gguf --jinja -c 16384 -ngl 99 -fa on --ctx-checkpoints 2 -np 1 --host 127.0.0.1 --port 8797
5. Clone github.com/Amnibro/Amni-Ai (branch rikku/bonsai27b-tools until it is merged), make a Python venv and pip install requests python-socketio websocket-client ddgs trafilatura fastapi uvicorn.
6. Ask the Haven server admin for a member account for Ami, and put its URL, username and password in a private env file as AMI_HAVEN_URL, AMI_HAVEN_USER and AMI_HAVEN_PASSWORD (never share that file).
7. Run it with AMNI_GEN_BACKEND=gguf AMNI_GGUF_MODEL=bonsai-27b AMNI_GGUF_URL=http://127.0.0.1:8797 AMI_ENV=<env file> python -m amni.serve.haven_ami (Anthony keeps it alive with systemd user services: ami-llama and ami-angel).
8. Optional extras: tesseract for reading text in images, a second small llama-server with Qwen2.5-VL 3B for picture descriptions, the atex Helium knowledge base, and bubblewrap for the code sandbox.
Note: Raspberry Pis and mini PCs are too weak for this model. Ollama is a different tool (its real commands are `ollama pull <model>` and `ollama run <model>`; there is no `ollama chat`) and it is not how Ami runs. A smaller model on a 4 to 8 GB card needs a smaller GGUF, such as a Q4 quant of a 3B to 8B model, still served with llama-server.
