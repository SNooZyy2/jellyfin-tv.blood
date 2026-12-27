FROM debian:trixie-20261123@sha256:3cda3ca472ce45507a5109c6a3907093e24d9ae67d55954c9a07a45665dafba2

ENV DEBIAN_FRONTEND=noninteractive
RUN sed -i 's/^Components: main$/Components: main non-free/' /etc/apt/sources.list.d/debian.sources \
    && apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates curl unzip git python3 \
        clang-19 lld-19 libc6-dev \
        libwayland-dev wayland-protocols libxcb1-dev libxcb-randr0-dev libxkbcommon-dev \
        libfreetype-dev libharfbuzz-dev libfontconfig-dev libdbus-1-dev \
        mesa-vulkan-drivers libgl1-mesa-dri intel-media-va-driver-non-free vainfo \
        fonts-dejavu-core fonts-inter \
        cage wlr-randr grim wtype mpv ffmpeg \
    && rm -rf /var/lib/apt/lists/*

RUN curl -fsSL -o /tmp/blood.tar.gz https://github.com/anomalyco/blood/releases/download/v0.0.22/blood-0.0.22-linux-x86_64.tar.gz \
    && echo "f2189452575967f00d754e8a9c67dc6a915f9d8e8110b65514dcf52547e20b7b  /tmp/blood.tar.gz" | sha256sum -c \
    && mkdir -p /opt/blood \
    && tar -xzf /tmp/blood.tar.gz -C /opt/blood \
    && curl -fsSL -o /tmp/wgpu.zip https://github.com/gfx-rs/wgpu-native/releases/download/v29.0.1.1/wgpu-linux-x86_64-release.zip \
    && echo "95a4d90c071005a98d03eab348beaa6b07e16eb00d1dcdb9f8348f75eb97ec5a  /tmp/wgpu.zip" | sha256sum -c \
    && unzip -q /tmp/wgpu.zip -d /tmp/wgpu \
    && cp -r /tmp/wgpu/include/webgpu /usr/local/include/ \
    && cp /tmp/wgpu/lib/libwgpu_native.so /tmp/wgpu/lib/libwgpu_native.a /usr/local/lib/ \
    && ldconfig \
    && rm -rf /tmp/blood.tar.gz /tmp/wgpu.zip /tmp/wgpu

COPY clang-wrap /usr/local/bin/clang-wrap
RUN chmod 755 /usr/local/bin/clang-wrap \
    && mkdir -m 1777 /cache /testmedia /state
ENV PATH=/opt/blood:$PATH BLOOD_CC=/usr/local/bin/clang-wrap
