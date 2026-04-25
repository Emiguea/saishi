from sqlalchemy import create_engine, Column, Integer, String, DateTime, ForeignKey, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from config import DATABASE_URL

Base = declarative_base()
engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Team(Base):
    __tablename__ = "teams"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False, unique=True)
    short_name = Column(String(20), nullable=True)
    logo = Column(String(255), nullable=True)
    
    matches_as_home = relationship("Match", back_populates="home_team", foreign_keys="Match.home_team_id")
    matches_as_away = relationship("Match", back_populates="away_team", foreign_keys="Match.away_team_id")
    
    def __repr__(self):
        return f"<Team(id={self.id}, name='{self.name}')>"

class Venue(Base):
    __tablename__ = "venues"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    capacity = Column(Integer, nullable=True)
    
    matches = relationship("Match", back_populates="venue")
    
    def __repr__(self):
        return f"<Venue(id={self.id}, name='{self.name}')>"

class Match(Base):
    __tablename__ = "matches"
    
    id = Column(Integer, primary_key=True, index=True)
    round = Column(Integer, nullable=False)
    match_date = Column(DateTime, nullable=True)
    home_team_id = Column(Integer, ForeignKey("teams.id"), nullable=False)
    away_team_id = Column(Integer, ForeignKey("teams.id"), nullable=False)
    venue_id = Column(Integer, ForeignKey("venues.id"), nullable=True)
    time_slot = Column(String(50), nullable=True)
    
    home_team = relationship("Team", back_populates="matches_as_home", foreign_keys=[home_team_id])
    away_team = relationship("Team", back_populates="matches_as_away", foreign_keys=[away_team_id])
    venue = relationship("Venue", back_populates="matches")
    
    def __repr__(self):
        return f"<Match(round={self.round}, {self.home_team} vs {self.away_team})>"

class TournamentConfig(Base):
    __tablename__ = "tournament_configs"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    start_date = Column(DateTime, nullable=True)
    end_date = Column(DateTime, nullable=True)
    max_rest_days = Column(Integer, default=1)
    max_consecutive_home = Column(Integer, default=2)
    max_consecutive_away = Column(Integer, default=2)

def init_db():
    Base.metadata.create_all(bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
