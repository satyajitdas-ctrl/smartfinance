from typing import Generic, TypeVar, Type, List, Optional, Any
from sqlalchemy.orm import Session

ModelT = TypeVar("ModelT")


class BaseRepository(Generic[ModelT]):
    """
    Generic Data-Access Repository enforcing strict tenant (`user_id`) isolation
    and clean persistence boundaries across all SQLAlchemy ORM models.
    """

    def __init__(self, model: Type[ModelT], db: Session):
        self.model = model
        self.db = db

    def get_by_id_for_user(self, entity_id: int, user_id: int) -> Optional[ModelT]:
        return (
            self.db.query(self.model)
            .filter(self.model.id == entity_id, self.model.user_id == user_id)
            .first()
        )

    def count_for_user(self, user_id: int) -> int:
        return self.db.query(self.model).filter(self.model.user_id == user_id).count()

    def create(self, instance: ModelT) -> ModelT:
        self.db.add(instance)
        self.db.commit()
        self.db.refresh(instance)
        return instance

    def create_many(self, instances: List[ModelT]) -> List[ModelT]:
        self.db.add_all(instances)
        self.db.commit()
        for inst in instances:
            self.db.refresh(inst)
        return instances

    def save(self, instance: ModelT) -> ModelT:
        self.db.commit()
        self.db.refresh(instance)
        return instance

    def delete(self, instance: ModelT) -> None:
        self.db.delete(instance)
        self.db.commit()
