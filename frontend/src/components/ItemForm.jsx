import { useState } from 'react'

export default function ItemForm({ item, categories, busy, onSave, onCancel }) {
  const [values, setValues] = useState({
    name: item?.name ?? '',
    category_id: item?.category_id ?? '',
    purchase_price: item?.purchase_price ?? '',
    purchase_date: item?.purchase_date ?? '',
    condition: item?.condition ?? '',
  })
  function change(event) {
    setValues({ ...values, [event.target.name]: event.target.value })
  }
  function submit(event) {
    event.preventDefault()
    onSave({ ...values, category_id: Number(values.category_id) })
  }
  return (
    <section className="panel form-panel" aria-labelledby="form-title">
      <h2 id="form-title">{item ? 'Edit item' : 'Add an inventory item'}</h2>
      <p className="muted">Keep the details that matter, from purchase to sale.</p>
      <form onSubmit={submit}>
        <fieldset disabled={busy}>
          <div className="form-grid">
            <div className="field"><label htmlFor="name">Item name</label>
              <input id="name" name="name" value={values.name} onChange={change} maxLength={160} required autoFocus />
            </div>
            <div className="field"><label htmlFor="category_id">Category</label>
              <select id="category_id" name="category_id" value={values.category_id} onChange={change} required>
                <option value="">Choose a category</option>
                {categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}
              </select>
            </div>
            <div className="field"><label htmlFor="purchase_price">Purchase price ($)</label>
              <input id="purchase_price" name="purchase_price" type="number" min="0" max="99999999.99" step="0.01" value={values.purchase_price} onChange={change} required />
            </div>
            <div className="field"><label htmlFor="purchase_date">Purchase date</label>
              <input id="purchase_date" name="purchase_date" type="date" value={values.purchase_date} onChange={change} required />
            </div>
            <div className="field"><label htmlFor="condition">Condition</label>
              <input id="condition" name="condition" placeholder="e.g. Used - good" maxLength={80} value={values.condition} onChange={change} required />
            </div>
          </div>
          <div className="form-actions">
            <button type="submit" className="primary">{busy ? 'Saving…' : item ? 'Save changes' : 'Add item'}</button>
            <button type="button" onClick={onCancel}>Cancel</button>
          </div>
        </fieldset>
      </form>
    </section>
  )
}
