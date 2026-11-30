"""Standard cursor-based pagination helper and DRF page number paginator."""

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class StandardPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response(self, data):
        return Response(
            {
                "count": self.page.paginator.count,
                "next": self.get_next_link(),
                "previous": self.get_previous_link(),
                "results": data,
            }
        )


def paginate_mongo_cursor(cursor, page: int, page_size: int) -> dict:
    """
    Utility for manual MongoDB cursor pagination.

    Returns a dict with `results`, `total`, `page`, `page_size`, `pages`.
    """
    page = max(1, page)
    page_size = min(max(1, page_size), 100)
    skip = (page - 1) * page_size

    total = cursor.count()  # note: requires cursor with no skip/limit applied yet
    results = list(cursor.skip(skip).limit(page_size))

    return {
        "results": results,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (total + page_size - 1) // page_size,
    }
