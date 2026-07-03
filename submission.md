## Codebase Map

### Component Overview
* **`models.py`**: Defines 7 SQLAlchemy database models (`User`, `Tag`, `Song`, `ListeningEvent`, `Rating`, `Playlist`, `Notification`) and 3 association tables (`friendships`, `song_tags`, `playlist_entries`). 

The `playlist_entries` table acts as a many-to-many join table tracking an explicit `position` integer to preserve playlist ordering, alongside metadata about who added the song and when.

* **`routes/`**: Acts as the controller layer containing HTTP endpoint definitions for system resources (`songs.py`, `playlists.py`, `users.py`, `feed.py`). These endpoints parse incoming URL query parameters or JSON request payloads and format outgoing responses. They are designed to be thin controllers that delegate all core work immediately to backend services.

* **`services/`**: The main business logic layer of the application (`streak_service.py`, `feed_service.py`, `search_service.py`, `notification_service.py`, `playlist_service.py`). These components query the database, calculate app states, validate business rules, and commit mutations back to the database.

### Architectural Patterns
* **Controller-Service Separation**: Routes never handle direct database updates or core application math. They serve strictly as serialization boundaries, passing primitive parameters to service modules and converting return values or errors into clean HTTP status codes and JSON envelopes.
* **Transactional Side Effects**: Complex app interactions trigger multi-step mutations within a single service transaction. For instance, recording a song playback involves both generating a persistent event log and modifying the state variables of the listening user model before completing the execution flow.

### Data Flow Tracing: User Records a Listening Event
1. **Trigger**: A client issues a `POST` request to the `/songs/<song_id>/listen` endpoint with a JSON body containing a `user_id`.
2. **Route Layer (`routes/songs.py`)**: The `listen(song_id)` controller extracts the `user_id` from the request JSON, verifies its presence, and passes both arguments into the service layer.
3. **Service Processing (`services/streak_service.py`)**: 
    * `record_listening_event(user_id, song_id)` calls `db.session.get(User, user_id)` to retrieve the current user instance from the database.
    * It instantiates a new `ListeningEvent` model bound to a UTC timestamp and stages it using `db.session.add(event)`.
    * It runs an internal helper function, `update_listening_streak(user, now)`, which computes the delta between the current date and `user.last_listened_at.date()` to determine whether to increment, maintain, or reset the user's daily consecutive streak value.
    * It stamps the current timestamp into `user.last_listened_at`.
4. **Persistence**: The service executes `db.session.commit()`, saving both the newly created event record and the modified user streak statistics to the database in a single transaction before returning the tracking data.

## Reproducing Bugs

### Issue #1: My listening streak keeps resetting

* **How you reproduced it** — The bug is already produced in `pytest tests/test_streaks.py -k test_streak_increments_on_sunday`. This test checks what happens when a user listens to a song on Saturday and another on Sunday. Before fixing the code, the test failed with an error because the streak counter reset to 1 instead of going up to 2.
* **How you found the root cause** — I opened `services/streak_service.py` to check how daily streaks are calculated. Inside the `update_listening_streak` function, I looked at the conditional `if/elif` statements. I knew I found the problem when I spotted an extra weekday restriction added to the end of the consecutive-day calculation.
* **The root cause** — The line responsible for adding days to a streak was written as `elif days_since_last == 1 and today.weekday() != 6:`. In Python, `weekday()` returns `6` on a Sunday. Because of that extra code, the app refused to increment streaks on Sundays. Instead, it skipped the calculation and dropped into the `else:` block, which resets the user's consecutive day streak back down to `1`.
* **Your fix and side-effect check** — I fixed this by deleting the weekday check entirely, changing the line to just `elif days_since_last == 1:`. Now, consecutive days are counted normally no matter what day of the week it is. Afterward, I ran the full test suite to make sure that standard mid-week streaks (like Monday to Tuesday) still work perfectly without any issues.