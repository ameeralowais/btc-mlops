#!/bin/sh
# Seed the (possibly empty, PVC-mounted) model dir with the bootstrap model.
if [ ! -f "$MODEL_DIR/model.joblib" ] && [ -d ./models-seed ]; then
  cp -n ./models-seed/* "$MODEL_DIR"/ 2>/dev/null || true
fi
exec "$@"
