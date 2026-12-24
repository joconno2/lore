# Coder container for the NetHack port. Upstream builds FROM python:3.10-slim with the DGM repo
# inside; here the base is the frozen AutoAscend image, so the coding agent can play test games
# with the same NetHack build and pinned clock the harness uses. The coding agent's own code is copied to /dgm;
# AutoAscend is copied to /aa when each container starts.
FROM aall/autoascend:frozen-clock

WORKDIR /dgm

COPY requirements_coder.txt .
# libfaketime pins the clock to a fixed date, which makes TLS certificates look invalid; pip runs without it
RUN LD_PRELOAD= pip install --no-cache-dir -r requirements_coder.txt

# AutoAscend is copied in with the host user's ownership; let git work on it as root
RUN git config --global --add safe.directory '*'

# Copy the coding agent into the container
COPY . .

# Keep the container running by default
ENTRYPOINT []
CMD ["tail", "-f", "/dev/null"]
