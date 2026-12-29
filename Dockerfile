# Run the CLI against a transcripts folder mounted from the host.
#
#   docker build -t agent-constellation .
#   docker run --rm -v ~/.claude:/transcripts:ro agent-constellation list
#   docker run --rm -v ~/.claude:/transcripts:ro agent-constellation cost latest
#   docker run --rm -v ~/.claude:/transcripts:ro \
#     agent-constellation score latest --markdown
#
# Mount read-only. The tool never writes to a transcript, and :ro means a bug
# here could not either.
#
# `serve` is deliberately not usable from a container. The server binds
# 127.0.0.1 and checks the Host header, so it is unreachable from outside the
# container by design -- see the comment at the top of constellation/server.py.
# Publishing it would mean binding 0.0.0.0 and handing a reader of your
# network every transcript on the machine. Run `constellation` on the host for
# the app; use this image for the commands that print or write a file.
FROM python:3.15-slim

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY constellation ./constellation

# No build step and no Python dependencies, so this is one install.
RUN pip install --no-cache-dir . && rm -rf /root/.cache

# Transcripts arrive as a mount rather than at ~/.claude/projects.
ENV CONSTELLATION_ROOT=/transcripts/projects
VOLUME ["/transcripts"]

# The container only ever reads a mount, so it does not need to be root.
RUN useradd --create-home --uid 10001 stargazer
USER stargazer

ENTRYPOINT ["constellation"]
CMD ["list"]
