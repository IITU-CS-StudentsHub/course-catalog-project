"""GraphQL (Strawberry): permissions per Table 5.1, DataLoaders, limits (SEC-09)."""

from collections import defaultdict
from datetime import datetime
from typing import Annotated

import strawberry
from fastapi import Depends
from graphql import GraphQLError
from sqlalchemy import func, select, tuple_
from sqlalchemy.orm import Session
from strawberry.dataloader import DataLoader
from strawberry.extensions import (
    DisableIntrospection,
    MaskErrors,
    MaxAliasesLimiter,
    QueryDepthLimiter,
)
from strawberry.fastapi import BaseContext, GraphQLRouter
from strawberry.permission import BasePermission
from strawberry.types import Info

import services
from auth import get_optional_user
from config import settings
from db import get_db
from models import Course, Enrollment, Lesson, LessonProgress, Student, User


def check_limit(limit: int) -> int:
    if not (1 <= limit <= 100):
        raise GraphQLError("limit must be between 1 and 100", extensions={"code": "BAD_USER_INPUT"})
    return limit


def parse_id(value: strawberry.ID) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        raise GraphQLError("Invalid ID", extensions={"code": "BAD_USER_INPUT"}) from None


def not_found_student() -> GraphQLError:
    # Missing and someone else's look the same (ADR-1, R6).
    return GraphQLError("Student not found", extensions={"code": "NOT_FOUND"})


def should_mask(error: GraphQLError) -> bool:
    """Hide unexpected exceptions; our GraphQLError and query errors stay visible."""
    original = error.original_error
    return original is not None and not isinstance(original, GraphQLError)


def batch_loader(db: Session, column, many: bool = False) -> DataLoader:
    """Collects keys in one pass and loads all rows with a single IN (...) query."""
    model = column.class_

    async def load(keys: list) -> list:
        rows = db.scalars(select(model).where(column.in_(keys))).all()
        groups = defaultdict(list)
        for row in rows:
            groups[getattr(row, column.key)].append(row)
        if many:
            return [groups[key] for key in keys]
        return [groups[key][0] if groups[key] else None for key in keys]

    return DataLoader(load_fn=load)


def enrolled_count_loader(db: Session) -> DataLoader:
    async def load(keys: list[str]) -> list[int]:
        stmt = (
            select(Enrollment.course_id, func.count(Enrollment.id))
            .where(Enrollment.course_id.in_(keys))
            .group_by(Enrollment.course_id)
        )
        counts = dict(db.execute(stmt).all())
        return [counts.get(key, 0) for key in keys]

    return DataLoader(load_fn=load)


def ready_lessons_loader(db: Session) -> DataLoader:
    async def load(keys: list[str]) -> list[list[Lesson]]:
        rows = db.scalars(
            select(Lesson)
            .where(Lesson.course_id.in_(keys), Lesson.video_status == "ready")
            .order_by(Lesson.position, Lesson.id)
        )
        groups = defaultdict(list)
        for lesson in rows:
            groups[lesson.course_id].append(lesson)
        return [groups[key] for key in keys]

    return DataLoader(load_fn=load)


def progress_loader(db: Session) -> DataLoader:
    async def load(keys: list[tuple[int, str]]) -> list[list[LessonProgress]]:
        rows = db.execute(
            select(LessonProgress, Lesson.course_id)
            .join(Lesson, Lesson.id == LessonProgress.lesson_id)
            .where(
                tuple_(LessonProgress.student_id, Lesson.course_id).in_(keys),
                Lesson.video_status == "ready",
            )
            .order_by(LessonProgress.updated_at.desc(), LessonProgress.lesson_id)
        )
        groups = defaultdict(list)
        for mark, course_id in rows:
            groups[mark.student_id, course_id].append(mark)
        return [groups[key] for key in keys]

    return DataLoader(load_fn=load)


class Context(BaseContext):
    """Per request: the session, the user and the loaders live for one request."""

    def __init__(self, db: Session, user: User | None):
        super().__init__()
        self.db = db
        self.user = user
        self.course = batch_loader(db, Course.id)
        self.student = batch_loader(db, Student.id)
        self.enrollments_of_course = batch_loader(db, Enrollment.course_id, many=True)
        self.enrollments_of_student = batch_loader(db, Enrollment.student_id, many=True)
        self.enrolled_count = enrolled_count_loader(db)
        self.ready_lessons = ready_lessons_loader(db)
        self.progress = progress_loader(db)


def get_context(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User | None, Depends(get_optional_user)],
) -> Context:
    return Context(db, user)


class IsAuthenticated(BasePermission):
    message = "Authentication required"

    def has_permission(self, source, info: Info, **kwargs) -> bool:
        return info.context.user is not None


class IsAdmin(BasePermission):
    message = "Admin role required"

    def has_permission(self, source, info: Info, **kwargs) -> bool:
        user = info.context.user
        return user is not None and user.role == "admin"


class IsSelfOrAdmin(BasePermission):
    """For Student fields: source is the student row itself."""

    message = "Not allowed to read this field"

    def has_permission(self, source, info: Info, **kwargs) -> bool:
        user = info.context.user
        return user is not None and services.can_access_student(user, int(source.id))


@strawberry.type(name="Lesson")
class LessonType:
    id: strawberry.ID
    position: int
    title: str
    duration_seconds: int
    is_preview: bool


@strawberry.type(name="Course")
class CourseType:
    id: strawberry.ID
    title: str
    description: str
    credits: int
    is_elective: bool
    likes: int
    level: str

    @strawberry.field
    async def enrolled_count(self, info: Info) -> int:
        return await info.context.enrolled_count.load(self.id)

    @strawberry.field
    async def lessons(self, info: Info) -> list[LessonType]:
        return await info.context.ready_lessons.load(self.id)

    @strawberry.field
    async def lessons_count(self, info: Info) -> int:
        return len(await info.context.ready_lessons.load(self.id))

    @strawberry.field
    async def duration_seconds(self, info: Info) -> int:
        lessons = await info.context.ready_lessons.load(self.id)
        return sum(lesson.duration_seconds for lesson in lessons)

    @strawberry.field(permission_classes=[IsAdmin])
    async def enrollments(self, info: Info) -> list["EnrollmentType"]:
        return await info.context.enrollments_of_course.load(self.id)


@strawberry.type(name="Student")
class StudentType:
    id: strawberry.ID
    name: str
    email: str | None = strawberry.field(permission_classes=[IsSelfOrAdmin])

    @strawberry.field(permission_classes=[IsSelfOrAdmin])
    async def enrollments(self, info: Info) -> list["EnrollmentType"]:
        return await info.context.enrollments_of_student.load(int(self.id))


@strawberry.type
class EnrollmentProgress:
    completed_lessons: int
    total_lessons: int
    percent: int
    next_lesson_id: strawberry.ID | None
    resume_lesson_id: strawberry.ID | None
    resume_position_seconds: int


@strawberry.type(name="Enrollment")
class EnrollmentType:
    id: strawberry.ID
    enrolled_at: datetime
    course_id: strawberry.Private[str]
    student_id: strawberry.Private[int]

    @strawberry.field
    async def course(self, info: Info) -> CourseType | None:
        return await info.context.course.load(self.course_id)

    @strawberry.field
    async def student(self, info: Info) -> StudentType | None:
        return await info.context.student.load(self.student_id)

    @strawberry.field
    async def progress(self, info: Info) -> EnrollmentProgress:
        user = info.context.user
        if user is None or not services.can_access_student(user, self.student_id):
            raise GraphQLError("Not allowed to read this progress", extensions={"code": "FORBIDDEN"})
        lessons = await info.context.ready_lessons.load(self.course_id)
        marks = await info.context.progress.load((self.student_id, self.course_id))
        progress = services.summarize_progress(
            [lesson.id for lesson in lessons],
            {mark.lesson_id for mark in marks if mark.completed_at is not None},
        )
        resume = next((mark for mark in marks if mark.completed_at is None and mark.position_seconds > 0), None)
        return EnrollmentProgress(
            completed_lessons=progress.completed_lessons,
            total_lessons=progress.total_lessons,
            percent=progress.percent,
            next_lesson_id=strawberry.ID(str(progress.next_lesson_id)) if progress.next_lesson_id is not None else None,
            resume_lesson_id=strawberry.ID(str(resume.lesson_id)) if resume else None,
            resume_position_seconds=resume.position_seconds if resume else 0,
        )


@strawberry.type(name="User")
class UserType:
    id: strawberry.ID
    email: str
    role: str
    student_id: strawberry.Private[int | None]

    @strawberry.field
    async def student(self, info: Info) -> StudentType | None:
        if self.student_id is None:
            return None
        return await info.context.student.load(self.student_id)


@strawberry.type
class Query:
    @strawberry.field
    def courses(
        self, info: Info, is_elective: bool | None = None, limit: int = 20
    ) -> list[CourseType]:
        stmt = select(Course).order_by(Course.likes.desc(), Course.id).limit(check_limit(limit))
        if is_elective is not None:
            stmt = stmt.where(Course.is_elective == is_elective)
        return info.context.db.scalars(stmt).all()

    @strawberry.field
    def course(self, info: Info, id: strawberry.ID) -> CourseType | None:
        return info.context.db.get(Course, str(id))

    @strawberry.field(permission_classes=[IsAuthenticated])
    def me(self, info: Info) -> UserType:
        return info.context.user

    @strawberry.field(permission_classes=[IsAdmin])
    def students(self, info: Info, limit: int = 20) -> list[StudentType]:
        stmt = select(Student).order_by(Student.id).limit(check_limit(limit))
        return info.context.db.scalars(stmt).all()

    @strawberry.field(permission_classes=[IsAuthenticated])
    def student(self, info: Info, id: strawberry.ID) -> StudentType:
        user = info.context.user
        student_id = parse_id(id)
        if not services.can_access_student(user, student_id):
            raise not_found_student()
        student = info.context.db.get(Student, student_id)
        if student is None:
            raise not_found_student()
        return student

    @strawberry.field(permission_classes=[IsAdmin])
    def enrollments(self, info: Info, limit: int = 20) -> list[EnrollmentType]:
        stmt = select(Enrollment).order_by(Enrollment.id).limit(check_limit(limit))
        return info.context.db.scalars(stmt).all()


@strawberry.type
class UserError:
    code: str
    message: str


@strawberry.input
class CreateStudentInput:
    name: str
    email: str


@strawberry.type
class CreateStudentPayload:
    student: StudentType | None = None
    user_errors: list[UserError] = strawberry.field(default_factory=list)


@strawberry.input
class EnrollInput:
    course_id: strawberry.ID
    student_id: strawberry.ID | None = None


@strawberry.type
class EnrollPayload:
    enrollment: EnrollmentType | None = None
    user_errors: list[UserError] = strawberry.field(default_factory=list)


@strawberry.type
class LikePayload:
    course: CourseType | None = None
    user_errors: list[UserError] = strawberry.field(default_factory=list)


def as_user_errors(err: services.ServiceError) -> list[UserError]:
    return [UserError(code=err.code, message=err.message)]


@strawberry.type
class Mutation:
    @strawberry.mutation(permission_classes=[IsAdmin])
    def create_student(self, info: Info, input: CreateStudentInput) -> CreateStudentPayload:
        name = input.name.strip()
        if len(name) < 2:
            return CreateStudentPayload(
                user_errors=[UserError(code="validation-error", message="Name must have at least 2 characters")]
            )
        try:
            student = services.create_student(info.context.db, name, input.email)
            return CreateStudentPayload(student=student)
        except services.ServiceError as err:
            return CreateStudentPayload(user_errors=as_user_errors(err))

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def enroll(self, info: Info, input: EnrollInput) -> EnrollPayload:
        user = info.context.user
        student_id = parse_id(input.student_id) if input.student_id is not None else None
        if student_id is not None and not services.can_access_student(user, student_id):
            raise not_found_student()
        try:
            enrollment = services.enroll(info.context.db, user, str(input.course_id), student_id)
            return EnrollPayload(enrollment=enrollment)
        except services.ServiceError as err:
            if err.code == "student-not-found":
                raise not_found_student() from None
            return EnrollPayload(user_errors=as_user_errors(err))

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def like_course(self, info: Info, id: strawberry.ID) -> LikePayload:
        try:
            course = services.like_course(info.context.db, str(id), info.context.user.id)
            return LikePayload(course=course)
        except services.ServiceError as err:
            return LikePayload(user_errors=as_user_errors(err))

    @strawberry.mutation(permission_classes=[IsAuthenticated])
    def unlike_course(self, info: Info, id: strawberry.ID) -> LikePayload:
        try:
            course = services.unlike_course(info.context.db, str(id), info.context.user.id)
            return LikePayload(course=course)
        except services.ServiceError as err:
            return LikePayload(user_errors=as_user_errors(err))


extensions = [
    QueryDepthLimiter(max_depth=5),
    MaxAliasesLimiter(max_alias_count=10),
    MaskErrors(should_mask_error=should_mask),
]
if not settings.graphql_introspection:
    extensions.append(DisableIntrospection())

schema = strawberry.Schema(query=Query, mutation=Mutation, extensions=extensions)
graphql_app = GraphQLRouter(
    schema,
    context_getter=get_context,
    graphql_ide=None if settings.is_production else "graphiql",
)
