import { useState } from 'react'

export default function SaleForm({ sale, itemId, items, platforms, busy, onSave, onCancel }) {
  const [values, setValues] = useState({
    item_id: sale?.item_id ?? itemId ?? '',
    platform_id: sale?.platform_id ?? '',
    sale_price: sale?.sale_price ?? '',
    shipping_cost: sale?.shipping_cost ?? '0.00',
    sale_date: sale?.sale_date ?? '',
  })
  const options = items.filter((item) => item.status === 'unsold' || item.id === sale?.item_id)
  const platform = platforms.find((entry) => entry.id === Number(values.platform_id))
  const fee = sale && Number(values.platform_id) === sale.platform_id ? sale.fee_percentage : platform?.fee_percentage
  function change(event) {
    setValues({ ...values, [event.target.name]: event.target.value })
  }
  function submit(event) {
    event.preventDefault()
    onSave({ ...values, item_id: Number(values.item_id), platform_id: Number(values.platform_id) })
  }
  return (
    <section className="panel form-panel" aria-labelledby="sale-form-title">
      <h2 id="sale-form-title">{sale ? 'Edit sale' : 'Record a sale'}</h2>
      <p className="muted">Marketplace fee: {fee ?? '—'}%. The fee percentage is saved with the sale.</p>
      <form onSubmit={submit}><fieldset disabled={busy}>
        <div className="form-grid">
          <div className="field"><label htmlFor="sale-item">Item</label>
            <select id="sale-item" name="item_id" value={values.item_id} onChange={change} disabled={Boolean(sale)} required autoFocus>
              <option value="">Choose an unsold item</option>
              {options.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
            </select>
          </div>
          <div className="field"><label htmlFor="sale-platform">Platform</label>
            <select id="sale-platform" name="platform_id" value={values.platform_id} onChange={change} required>
              <option value="">Choose a platform</option>
              {platforms.map((entry) => <option key={entry.id} value={entry.id}>{entry.name}</option>)}
            </select>
          </div>
          <div className="field"><label htmlFor="sale-price">Sale price ($)</label>
            <input id="sale-price" name="sale_price" type="number" min="0" max="99999999.99" step="0.01" value={values.sale_price} onChange={change} required />
          </div>
          <div className="field"><label htmlFor="sale-shipping">Shipping cost ($)</label>
            <input id="sale-shipping" name="shipping_cost" type="number" min="0" max="99999999.99" step="0.01" value={values.shipping_cost} onChange={change} required />
          </div>
          <div className="field"><label htmlFor="sale-date">Sale date</label>
            <input id="sale-date" name="sale_date" type="date" value={values.sale_date} onChange={change} required />
          </div>
        </div>
        <div className="form-actions">
          <button className="primary" type="submit">{busy ? 'Saving…' : sale ? 'Save sale' : 'Record sale'}</button>
          <button type="button" onClick={onCancel}>Cancel</button>
        </div>
      </fieldset></form>
    </section>
  )
}
