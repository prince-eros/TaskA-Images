from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from utils.request_handler import RequestHandler


class BaseSource(ABC):
    name: str = ""
    default_license: str = "unknown"
    requires_api_key: bool = True

    def __init__(self, api_key: str, request_handler: RequestHandler) -> None:
        self.api_key = api_key
        self.request_handler = request_handler

    @abstractmethod
    def search(self, query: str, page: int, per_page: int) -> List[Dict[str, Any]]:
        """Search source and return standardized image metadata dictionaries."""

    def prepare_for_download(self, item: Dict[str, Any]) -> None:
        """Optional hook for source-specific compliance calls before image download."""

    def _item(
        self,
        item_id: str,
        image_url: str,
        width: int,
        height: int,
        license_name: Optional[str] = None,
        download_location: Optional[str] = None,
        **extra_fields: Any,
    ) -> Dict[str, Any]:
        item: Dict[str, Any] = {
            "id": str(item_id),
            "image_url": image_url,
            "width": self._to_int(width),
            "height": self._to_int(height),
            "source": self.name,
            "license": license_name or self.default_license,
        }
        if download_location:
            item["download_location"] = download_location
        item.update(extra_fields)
        return item

    @staticmethod
    def _to_int(value: Any) -> int:
        try:
            if value is None:
                return 0
            return int(value)
        except (TypeError, ValueError):
            return 0
