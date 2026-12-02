import "server-only";

/** PostgREST caps one response (1,000 rows by default), so large reads must be paged. */
const PAGE_SIZE = 1000;

type PageResult<T> = { data: T[] | null; error: { message: string } | null };

/**
 * Reads every row of a query, one page at a time.
 *
 * A plain `select` silently returns only the first 1,000 rows, which made attendance reports and
 * CSV exports undercount big sections. The caller must pass a stable `.order(...)` so pages are
 * complete and never repeat a row.
 */
export async function fetchAllRows<T>(
  page: (from: number, to: number) => PromiseLike<PageResult<T>>,
): Promise<T[]> {
  const rows: T[] = [];
  for (let from = 0; ; from += PAGE_SIZE) {
    const { data, error } = await page(from, from + PAGE_SIZE - 1);
    if (error) throw new Error(error.message);
    const got = data ?? [];
    rows.push(...got);
    if (got.length < PAGE_SIZE) return rows;
  }
}
