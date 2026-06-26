# JSON Filter Mode Design

**Date:** 2026-06-26  
**Feature:** MongoDB Compass-style multi-condition JSON filter for the job table

---

## Context

The existing search bar supports single-term text search (backend converts to `$regex` OR across all schema fields, or a specific field). Users need multi-condition parallel search such as `{ "status": "active", "region": "us" }`, similar to MongoDB Compass's Filter bar.

---

## UX

SearchBar gets two tabs: **Text** (existing behaviour, unchanged) and **Filter** (new JSON mode). The modes are mutually exclusive.

- **Text mode**: current input + field dropdown, no change
- **Filter mode**: monospace `<textarea>`, 300 ms debounce, inline JSON validation error if the input is not valid JSON (no request sent until valid)

Tab switch resets page to 1 and clears the other mode's value.

---

## URL State

```
text mode:   ?q=google&field=company&page=2
json mode:   ?mode=json&filter=%7B%22status%22%3A%22active%22%7D&page=1
```

Shareable / bookmarkable. Switching back to Text clears the filter param.

---

## Architecture

```
SearchBar (mode tab toggle)
  ↓ onChange({ mode, jsonFilter })
useUrlState  →  ?mode=json&filter=<encoded>
  ↓
useJobs  →  api.filterJobs(parsedFilter, page, pageSize)
  ↓
POST /api/jobs/filter  { filter: {...}, page, page_size }
  ↓
validate_read_filter()   ← new, in mongo_guards.py
  ↓
JobRepository.search(filter, skip, limit)   ← existing, reused
```

---

## Backend Changes

### `app/security/mongo_guards.py` — new function `validate_read_filter`

```python
ALLOWED_OPERATORS = frozenset({
    "$eq", "$ne", "$gt", "$gte", "$lt", "$lte",
    "$in", "$nin", "$and", "$or", "$not", "$nor",
    "$regex", "$options",
})

def validate_read_filter(obj: Any, *, _depth: int = 0) -> None:
    """Recursively validate a MongoDB read filter.

    Whitelists only safe comparison/logical operators. Mutates $regex
    values in-place via re.escape() to prevent ReDoS.
    Raises ValidationError for any disallowed operator or excessive nesting.
    """
    if _depth > 10:
        raise ValidationError("Filter too deeply nested")
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key.startswith("$"):
                if key not in ALLOWED_OPERATORS:
                    raise ValidationError(f"Operator {key!r} is not allowed")
                if key == "$regex" and isinstance(value, str):
                    obj[key] = re.escape(value)   # mutate in-place
            validate_read_filter(value, _depth=_depth + 1)
    elif isinstance(obj, list):
        for item in obj:
            validate_read_filter(item, _depth=_depth + 1)
```

### `app/services/job_service.py` — new method `filter_jobs`

```python
async def filter_jobs(self, filter_obj: dict, page: int, page_size: int) -> dict:
    page, page_size = self._clamp_page(page, page_size)
    validate_read_filter(filter_obj)          # mutates $regex in-place
    skip = (page - 1) * page_size
    docs = await self._repo.search(filter_obj, skip=skip, limit=page_size)
    total = await self._repo.count(filter_obj, estimated=False)
    return {
        "items": [serialize_doc(d) for d in docs],
        "page": page, "page_size": page_size,
        "total": total, "estimated": False,
    }
```

`JobRepository.search()` already exists — no repo changes needed.

### `app/routers/jobs.py` — new endpoint

```python
class FilterRequest(BaseModel):
    filter: dict
    page: int = Field(1, ge=1)
    page_size: int = Field(20, ge=1)

@router.post("/jobs/filter", response_model=JobListResponse)
async def filter_jobs(
    body: FilterRequest,
    service: JobService = Depends(get_job_service),
):
    return JobListResponse(**await service.filter_jobs(body.filter, body.page, body.page_size))
```

### Tests

**`tests/test_guards.py`** — new cases for `validate_read_filter`:
- Valid: `{"status": "active"}`, `{"$or": [...]}`, `{"a": {"$gt": 1}}`
- Blocked: `{"$where": "..."}`, nested `{"field": {"$where": "..."}}`, depth > 10
- `$regex` escape: `{"name": {"$regex": "a.*b"}}` → value becomes `"a\\.\\*b"`

**`tests/test_api.py`** — new cases for `POST /api/jobs/filter`:
- 200 with valid equality filter
- 200 with `$or` / comparison operators
- 400 with forbidden operator (`$where`)
- 200 with pagination
- READ_ONLY mode is unaffected (filter is a read operation)

---

## Frontend Changes

### `src/hooks/useUrlState.ts`

Add to `BoardState`:
```ts
mode: "text" | "json"   // default "text", only written to URL when "json"
jsonFilter: string       // default "", only written to URL when non-empty in json mode
```

Mode or filter changes reset `page` to 1.

### `src/hooks/useJobs.ts`

```ts
const isJsonMode = state.mode === "json" && state.jsonFilter.trim().length > 0;

queryFn: () => {
  if (isJsonMode) {
    try {
      return api.filterJobs(JSON.parse(state.jsonFilter), state.page, state.pageSize);
    } catch {
      return Promise.reject(new Error("Invalid JSON"));
    }
  }
  return searching
    ? api.searchJobs(state.q, state.field, state.page, state.pageSize)
    : api.listJobs(state.page, state.pageSize);
},
queryKey: ["jobs", state.mode, state.q, state.field, state.jsonFilter, state.page, state.pageSize],
```

### `src/lib/api.ts`

```ts
filterJobs: (filter: object, page: number, pageSize: number) =>
  request<JobListResponse>("/api/jobs/filter", {
    method: "POST",
    body: JSON.stringify({ filter, page, page_size: pageSize }),
  }),
```

### `src/components/SearchBar.tsx`

- Props: add `mode: "text" | "json"` and `jsonFilter: string`
- `onChange` type: extend to accept `{ mode?: "text"|"json"; jsonFilter?: string }`
- Render two tab buttons ("Text" / "Filter") using existing `Button` primitive
- `mode === "text"`: existing input + field Select (unchanged)
- `mode === "json"`: `<textarea>` with monospace font, 300 ms debounce, local JSON validation → inline error message if invalid

### `src/App.tsx`

Pass `state.mode` and `state.jsonFilter` to `<SearchBar>`. The existing `onChange` handler already spreads the patch into `update()`, so no further changes needed.

---

## Security Notes

- Whitelist approach: only explicitly listed operators are permitted
- `$where`, `$function`, `$accumulator`, `$expr`, `$jsonSchema`, `$text`, and all other unlisted operators are rejected with 400
- `$regex` values are auto-escaped via `re.escape()` (same protection as text search, prevents ReDoS)
- Recursive validation to depth 10 prevents stack exhaustion via deeply nested objects

---

## Verification Checklist

1. `cd backend && pytest` — all tests pass including new guard + API tests
2. `cd frontend && npm run build` — TypeScript typecheck passes
3. Manual:
   - Switch to Filter tab → input `{ "status": "active" }` → table filters correctly
   - Input invalid JSON → inline error shown, no network request fired
   - Input `{ "$where": "1" }` → backend returns 400, UI shows error
   - `$regex` escape: `{ "name": { "$regex": "a.*" } }` only matches documents containing the literal string `"a.*"`
   - Copy URL in filter mode → paste in new tab → filter state restored
   - Switch back to Text tab → JSON filter cleared, normal search resumes
