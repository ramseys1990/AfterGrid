FROM docker:28-cli
RUN apk add --no-cache python3
WORKDIR /app
COPY worker.py community_policy.py core_release_approval.py core_update_tools.py recovery_assets.py portable_image_identity.py portable_image_archive.py portable_image_admission.py portable_image_package.py portable_reader.py tailscale_status.py ./
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
LABEL org.aftergrid.recovery-core-only="1" org.aftergrid.recovery-offline="1"
CMD ["python3", "/app/worker.py"]


