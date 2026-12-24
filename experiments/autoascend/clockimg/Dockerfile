FROM aall/autoascend:frozen
RUN apt-get update && apt-get install -y faketime && rm -rf /var/lib/apt/lists/*
ENV LD_PRELOAD=/usr/lib/x86_64-linux-gnu/faketime/libfaketime.so.1
ENV FAKETIME="@2026-06-22 12:00:00"
ENV TZ=UTC
