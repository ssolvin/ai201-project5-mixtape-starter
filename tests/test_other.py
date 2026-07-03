"""
tests/test_other.py — Mixtape

Tests for other functionality.
"""
import pytest
from datetime import datetime, timedelta, timezone
from app import create_app, db
from models import User, Song, ListeningEvent
from services.feed_service import get_friends_listening_now

@pytest.fixture
def app():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()

def test_friends_listening_now_excludes_old_events(app):
    """get_friends_listening_now should not include songs from 12 hours ago."""
    with app.app_context():
        # 1. Setup a user and a friend
        user = User(username="me", email="me@test.com")
        friend = User(username="friend", email="friend@test.com")
        song = Song(title="Old Track", artist="Artist", shared_by="some_user")
        
        db.session.add_all([user, friend, song])
        db.session.commit()
        
        # Make them friends
        user.friends.append(friend)
        db.session.commit()

        # 2. Create a listening event from 12 hours ago
        twelve_hours_ago = datetime.now(timezone.utc) - timedelta(hours=12)
        event = ListeningEvent(user_id=friend.id, song_id=song.id, listened_at=twelve_hours_ago)
        db.session.add(event)
        db.session.commit()

        # 3. Fetch the feed and verify the bug
        feed = get_friends_listening_now(user.id)
        
        # BEFORE FIX: This assertion will FAIL because len(feed) == 1
        # AFTER FIX: This assertion will PASS because len(feed) == 0
        assert len(feed) == 0