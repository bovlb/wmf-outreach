## `GET /users/{username}/stats.json`

### Request

```http
GET https://outreachdashboard.wmflabs.org/users/<username>/stats.json
```

**Path parameters**

- `username` (string, required): Dashboard username to summarize, URL-encoded as a single path segment.

Verified against the live Dashboard on 2026-11-09. The old
`/user_stats.json?username=...` URL returns HTML rather than stats JSON.
The replacement retains the `courses_details` and `max_project` fields,
so this service's public `/api` endpoints and cached payload format are unchanged.
Upstream routes and response template:
[routes.rb](https://github.com/WikiEducationFoundation/WikiEduDashboard/blob/master/config/routes.rb),
[stats.json.jbuilder](https://github.com/WikiEducationFoundation/WikiEduDashboard/blob/master/app/views/user_profiles/stats.json.jbuilder).

---

### Response

**Content-Type:** `application/json`

**Top-level fields**

- `user_recent_uploads` (array): Recent Commons uploads attributed to the user.
- `courses_details` (array): Course enrollments (both instructor and student roles), with course identifiers and basic metadata.
- `as_instructor` (object): Aggregate stats for courses where the user is an instructor.
- `by_students` (object): Aggregate stats produced by the user’s students (across instructor courses).
- `as_student` (object): Aggregate stats for courses where the user is a student.
- `max_project` (string): Project name with the user’s maximum activity.

---

### `user_recent_uploads[]`

Schema for each item:

- `id` (number): Upload ID.
- `uploaded_at` (string, ISO-8601): Upload time.
- `usage_count` (number | null): Usage count.
- `url` (string): Commons file page URL.
- `thumburl` (string | null): Thumbnail URL.
- `file_name` (string): Filename.
- `uploader` (string): Uploader username.

---

### `courses_details[]`

Schema for each item:

- `course_id` (number): ID of the enrollment row in the Dashboard response.
- `course_title` (string)
- `course_school` (string)
- `course_term` (string)
- `user_count` (number)
- `user_role` (string)
- `course_slug` (string): Identifies the course. A user with multiple roles in a course can have multiple rows with the same slug.

---

### `as_instructor`

Aggregate instructor stats:

- `course_string_prefix` (string)
- `courses_count` (number)
- `user_count` (number)
- `trained_percent` (string)

---

### `by_students`

Aggregate student output (string values often abbreviated with K/M):

- `word_count` (string)
- `references_count` (string)
- `view_sum` (string)
- `article_count` (string)
- `new_article_count` (string)
- `upload_count` (string)
- `uploads_in_use_count` (number)
- `upload_usage_count` (number)

---

### `as_student`

Aggregate stats for courses where user is a student:

- `course_string_prefix` (string)
- `individual_courses_count` (number)
- `individual_word_count` (string)
- `individual_references_count` (string)
- `individual_article_count` (string)
- `individual_upload_count` (string)
- `individual_upload_usage_count` (string)

---

### Notes

- Numeric values are inconsistently typed (numbers vs strings with K/M).
- Some fields may be `null`.
- Role labels are capitalized (`Student`, `Instructor`). Role checks in this
  service accept either case and preserve the original label in responses.
- The service lists and counts each course once by slug. It prefers the
  instructor enrollment for display and derives the user-level role flags from
  all enrollments.
