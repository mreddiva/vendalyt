import { useEffect, useState } from 'react'
import { api } from '../api'
import ItemForm from '../components/ItemForm'
import ItemTable from '../components/ItemTable'
import SaleForm from '../components/SaleForm'
import SalesTable from '../components/SalesTable'

function fetchInventory(signal) {
  return Promise.all([api('/items', { signal }), api('/categories', { signal }), api('/platforms', { signal }), api('/sales', { signal })])
}

export default function Inventory() {
  const [items, setItems] = useState([])
  const [categories, setCategories] = useState([])
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [form, setForm] = useState(null)
  const [sales, setSales] = useState([])
  const [platforms, setPlatforms] = useState([])
  const [saleForm, setSaleForm] = useState(null)
  async function refresh() {
    const [nextItems, nextCategories, nextPlatforms, nextSales] = await fetchInventory()
    setItems(nextItems)
    setCategories(nextCategories)
    setPlatforms(nextPlatforms)
    setSales(nextSales)
  }
  useEffect(() => {
    const controller = new AbortController()
    fetchInventory(controller.signal).then(([nextItems, nextCategories, nextPlatforms, nextSales]) => {
      setItems(nextItems)
      setCategories(nextCategories)
      setPlatforms(nextPlatforms)
      setSales(nextSales)
    }).catch((failure) => {
      if (failure.name !== 'AbortError') setError(failure.message)
    }).finally(() => {
      if (!controller.signal.aborted) setLoading(false)
    })
    return () => controller.abort()
  }, [])
  async function reload() {
    setLoading(true)
    setError('')
    try { await refresh() } catch (failure) { setError(failure.message) }
    finally { setLoading(false) }
  }
  async function mutate(path, method, body, confirmation) {
    setBusy(true)
    setError('')
    setMessage('')
    let saved = false
    try {
      await api(path, { method, ...(body ? { body: JSON.stringify(body) } : {}) })
      saved = true
      setForm(null)
      setSaleForm(null)
      setMessage(confirmation)
      await refresh()
    } catch (failure) {
      setError(saved ? `Your change was saved, but the list could not refresh. ${failure.message} Use Refresh to reload it.` : failure.message)
    } finally { setBusy(false) }
  }
  function save(values) {
    mutate(form.item ? `/items/${form.item.id}` : '/items', form.item ? 'PUT' : 'POST', values, form.item ? 'Item updated.' : 'Item added.')
  }
  function remove(item) {
    if (window.confirm(`Delete “${item.name}”? This cannot be undone.`)) {
      mutate(`/items/${item.id}`, 'DELETE', null, 'Item deleted.')
    }
  }
  function openSale(sale = null, itemId = '') {
    setForm(null)
    setSaleForm({ sale, itemId })
    setMessage('')
  }
  function saveSale(values) {
    const sale = saleForm.sale
    mutate(sale ? `/sales/${sale.id}` : '/sales', sale ? 'PUT' : 'POST', values, sale ? 'Sale updated.' : 'Sale recorded.')
  }
  function removeSale(sale) {
    if (window.confirm(`Delete the sale for “${sale.item_name}”? The item will become unsold.`)) {
      mutate(`/sales/${sale.id}`, 'DELETE', null, 'Sale deleted. Item is unsold again.')
    }
  }
  return (
    <>
      <header className="page-header">
        <div><p className="eyebrow">YOUR RESELLING WORKSPACE</p><h1>Inventory</h1><p className="muted">Every find, organized. Every purchase, accounted for.</p></div>
        <button className="primary" disabled={loading || busy || categories.length === 0} onClick={() => { setSaleForm(null); setForm({ item: null }); setMessage(''); }}>+ Add item</button>
      </header>
      <div className="section-actions"><button disabled={loading || busy || !platforms.length || !items.some((item) => item.status === 'unsold')} onClick={() => openSale()}>Record a sale</button></div>
      {error && <div className="notice error" role="alert">{error}</div>}
      {message && <div className="notice success" role="status">{message}</div>}
      {form && <ItemForm key={form.item?.id ?? 'new'} item={form.item} categories={categories} busy={busy} onSave={save} onCancel={() => setForm(null)} />}
      {saleForm && <SaleForm key={saleForm.sale?.id ?? `new-${saleForm.itemId}`} sale={saleForm.sale} itemId={saleForm.itemId} items={items} platforms={platforms} busy={busy} onSave={saveSale} onCancel={() => setSaleForm(null)} />}
      <section className="panel" aria-labelledby="inventory-title" aria-busy={loading || busy}>
        <div className="panel-heading"><div><h2 id="inventory-title">Your items <span className="count">{items.length}</span></h2><p className="muted">Purchase details and current availability.</p></div><button disabled={loading || busy} onClick={reload}>Refresh</button></div>
        {loading ? <p className="empty" role="status">Loading your inventory…</p> : error && items.length === 0 ? <p className="empty">Inventory could not be loaded. Use Refresh to try again.</p> : <ItemTable items={items} busy={busy} onEdit={(item) => { setSaleForm(null); setForm({ item }); setMessage(''); }} onRecordSale={(item) => openSale(null, item.id)} onDelete={remove} />}
      </section>
      <section className="panel" aria-labelledby="sales-title"><div className="panel-heading"><div><h2 id="sales-title">Sales</h2><p className="muted">Your completed sales and actual profit.</p></div></div>
        {loading ? <p className="empty">Loading sales…</p> : error && !sales.length ? <p className="empty">Sales could not be loaded. Use Refresh to try again.</p> : <SalesTable sales={sales} busy={busy} onEdit={(sale) => openSale(sale)} onDelete={removeSale} />}
      </section>
    </>
  )
}
