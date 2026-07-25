from datetime import datetime, timezone

from sqlmodel import Relationship, SQLModel, Field

class User(SQLModel, table=True):
    """ Saves user record """

    __tablename__ = "user"

    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True)
    firstname: str = Field(max_length=50)
    lastname: str = Field(max_length=50)
    password: str = Field()
    phoneNumber: str | None = Field(default=None, max_length=14)
    profileImageUrl: str | None = None

    flags: "UserFlags" = Relationship(
        sa_relationship_kwargs={"uselist": False}
    )
    

class UserFlags(SQLModel, table=True):
    """"""

    __tablename__ = "user_flags"
    id: int | None = Field(default=None, primary_key=True)
    userEmail: str = Field(foreign_key="user.email", unique=True, index=True)
    isDeletedAt: datetime | None = None 
    isUpdatedAt: datetime | None = None 
    isCreatedAt: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    lastSeenAt: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    isTutor: bool = Field(default=False)
    isPhoneNumberVerified: bool = Field(default=False)