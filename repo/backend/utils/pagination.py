"""Pagination helper for SQLAlchemy queries."""
from flask import request


class Pagination:
    def __init__(self, query, page=None, per_page=20):
        self.page = page or int(request.args.get('page', 1))
        self.per_page = per_page
        self.total = query.count()
        self.items = query.offset((self.page - 1) * per_page).limit(per_page).all()
        self.pages = max(1, (self.total + per_page - 1) // per_page)
        self.has_prev = self.page > 1
        self.has_next = self.page < self.pages
        self.prev_num = self.page - 1 if self.has_prev else None
        self.next_num = self.page + 1 if self.has_next else None

    def iter_pages(self, left_edge=2, right_edge=2, left_current=2, right_current=3):
        last = 0
        for num in range(1, self.pages + 1):
            if (num <= left_edge or
                (self.page - left_current <= num <= self.page + right_current) or
                num > self.pages - right_edge):
                if last + 1 != num:
                    yield None
                yield num
                last = num
