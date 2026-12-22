FROM docker:28-cli AS update-runtime
RUN apk add --no-cache python3
WORKDIR /app
COPY core_release_approval.py core_update_tools.py recovery_assets.py portable_image_identity.py portable_image_archive.py ./
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

# Build explicitly with --target updater. No running service or new port.
# The same update engine remains available to the worker during transition.
FROM update-runtime AS updater
LABEL org.aftergrid.component="updater" org.aftergrid.updater.version="1.3.1" org.aftergrid.updater.protocol="1" org.aftergrid.updater.dispatch="1"
ENTRYPOINT ["python3", "/app/core_update_tools.py"]
CMD ["--help"]

# Default Compose build remains the existing worker.
FROM update-runtime AS worker
COPY routing-build.yaml routing-serve.yaml ./
COPY worker.py community_policy.py portable_image_admission.py portable_image_package.py portable_reader.py tailscale_status.py routing_builder_lifecycle.py routing_budget_selection.py ./
LABEL org.aftergrid.recovery-core-only="1" org.aftergrid.recovery-offline="1"
CMD ["python3", "/app/worker.py"]
