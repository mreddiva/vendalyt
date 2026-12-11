export default function ReportFilters({ values, categories, platforms, busy, onChange, onApply, onReset }) {
  function change(event) {
    onChange({ ...values, [event.target.name]: event.target.value })
  }
  return (
    <form className="panel filters" onSubmit={(event) => { event.preventDefault(); onApply(); }}>
      <fieldset disabled={busy}>
        <div className="filter-grid">
          <div className="field"><label htmlFor="filter-platform">Platform</label><select id="filter-platform" name="platform_id" value={values.platform_id} onChange={change}>
            <option value="">All platforms</option>{platforms.map((entry) => <option key={entry.id} value={entry.id}>{entry.name}</option>)}
          </select></div>
          <div className="field"><label htmlFor="filter-category">Category</label><select id="filter-category" name="category_id" value={values.category_id} onChange={change}>
            <option value="">All categories</option>{categories.map((entry) => <option key={entry.id} value={entry.id}>{entry.name}</option>)}
          </select></div>
          <div className="field"><label htmlFor="filter-start">Start date</label><input id="filter-start" type="date" name="start_date" value={values.start_date} onChange={change} /></div>
          <div className="field"><label htmlFor="filter-end">End date</label><input id="filter-end" type="date" name="end_date" min={values.start_date || undefined} value={values.end_date} onChange={change} /></div>
        </div>
        <div className="form-actions"><button className="primary" type="submit">{busy ? 'Loading…' : 'Apply filters'}</button><button type="button" onClick={onReset}>Reset filters</button></div>
      </fieldset>
    </form>
  )
}
