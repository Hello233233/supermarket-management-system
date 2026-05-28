"""QR label generation for product batches."""

from __future__ import annotations

import base64
from io import BytesIO

import qrcode


class BatchLabelService:
    def build_data_uri(self, batch_id: str) -> str:
        image = qrcode.make(batch_id)
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
        return f"data:image/png;base64,{encoded}"
