# NVIDIA Fixer を動かすコンテナ。重みは入れず、動かすときに /work/models へつなぐ。
FROM nvcr.io/nvidia/cosmos/cosmos-predict2-container:1.2@sha256:2ebbeacf84bdd05d7fb71d856308dad7433dbd576a73a2b87a4fba01cc919300

# cosmos-predict2 の依存は、元のイメージに入っているバージョンを使う
RUN pip install --no-cache-dir --no-deps --require-hashes --requirement /dev/stdin <<REQUIREMENTS
cosmos-predict2==1.0.9 --hash=sha256:e1abd1fe85a4550a8259551cd38a3ecb1e2a8c4da4280a3813919ded261d074a
natsort==8.4.0 --hash=sha256:4732914fb471f56b5cce04d7bae6f164a592c7712e1c85f9ef585e197299521c
REQUIREMENTS

ADD https://github.com/nv-tlabs/Fixer.git#b39dfcaf4eeec90dc943b057ff368c16252c6c6e /work

# Fixer のコードが Hugging Face の名前で読む設定。作業フォルダーが /work なら、同じ名前のこのフォルダーが使われる
ADD --checksum=sha256:70e8603120cc387316aa3bc7f08cb2872f6b6eb6eff6f25df1b88b6b76389e81 \
    https://huggingface.co/Efficient-Large-Model/Sana_1600M_1024px_diffusers/resolve/ac0da2ff55fbe434795be0dce883042e4d49e2fc/scheduler/scheduler_config.json \
    /work/Efficient-Large-Model/Sana_1600M_1024px_diffusers/scheduler/scheduler_config.json

WORKDIR /work
