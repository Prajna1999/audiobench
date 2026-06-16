FROM python:3.12-slim
RUN apt-get update && apt-get install -y libjemalloc2 && rm -rf /var/lib/apt/lists/* \
    && ln -s $(find /usr/lib -name 'libjemalloc2.so.2' | head -1) /usr/local/lib/libjemalloc2.so.2
WORKDIR /bench
COPY bench_audio_memory_linux.py .
CMD ["python", "bench_audio_memory_linux.py"]