from app.repositories.schedule import ScheduleRepository
from app.schemas.schedule import SchedulePage, ScheduleQuery, SessionSummary


class ScheduleService:
    def __init__(self, repository: ScheduleRepository) -> None:
        self.repository = repository

    def search(self, query: ScheduleQuery) -> SchedulePage:
        term = (query.q or "").casefold()
        matches = [
            row for row in self.repository.list_sessions(query.date)
            if (query.trainer_id is None or row.trainer_id == query.trainer_id)
            and (query.class_type_id is None or row.class_type_id == query.class_type_id)
            and (query.hall_id is None or row.hall_id == query.hall_id)
            and (term in row.title.casefold() or term in row.class_type.casefold())
        ]
        # Стабильная сортировка сохраняет порядок по id при одинаковом времени.
        matches.sort(key=lambda row: row.id)
        matches.sort(key=lambda row: row.starts_at, reverse=query.sort == "-starts_at")
        if query.sort == "title":
            matches.sort(key=lambda row: row.title.casefold())
        return SchedulePage(
            items=matches[query.offset:query.offset + query.limit], total=len(matches)
        )

    def get(self, session_id: int) -> SessionSummary | None:
        return self.repository.get_session(session_id)
