# Everything that Full mode needs, and the command writing-check.
FROM python:3.12-slim@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76

RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

COPY docker/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --disable-pip-version-check -r /tmp/requirements.txt \
    && pip check \
    && rm /tmp/requirements.txt

COPY . /opt/improve-writing
RUN ln -s /opt/improve-writing/scripts/writing_check.py /usr/local/bin/writing-check \
    && writing-check --help \
    && PYTHONDONTWRITEBYTECODE=1 python /opt/improve-writing/scripts/reader_load.py --selftest
