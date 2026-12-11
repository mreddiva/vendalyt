import { currency } from '../api'

export default function ItemTable({ items, busy, onEdit, onDelete, onRecordSale }) {
  if (items.length === 0) return <div className="empty"><h2>Your next find starts here.</h2><p>Add your first item to start tracking your inventory.</p></div>
  return (
    <div className="table-scroll">
      <table>
        <caption className="sr-only">Inventory items and purchase details</caption>
        <thead><tr><th scope="col">Item</th><th scope="col">Category</th><th scope="col">Purchase price</th><th scope="col">Purchased</th><th scope="col">Status</th><th scope="col">Actions</th></tr></thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.id}>
              <td><strong>{item.name}</strong><span className="item-condition">{item.condition}</span></td>
              <td>{item.category_name}</td>
              <td className="money">{currency(item.purchase_price)}</td>
              <td><time dateTime={item.purchase_date}>{item.purchase_date}</time></td>
              <td><span className={`badge ${item.status}`}>{item.status === 'sold' ? 'Sold' : 'Unsold'}</span></td>
              <td><div className="row-actions">
                {item.status === 'unsold' && <button disabled={busy} onClick={() => onRecordSale(item)} aria-label={`Record sale for ${item.name}`}>Sell</button>}
                <button disabled={busy} onClick={() => onEdit(item)} aria-label={`Edit ${item.name}`}>Edit</button>
                <button disabled={busy || item.status === 'sold'} onClick={() => onDelete(item)} className="danger" aria-label={`Delete ${item.name}`} title={item.status === 'sold' ? 'Delete the sale before deleting this item.' : 'Delete item'}>Delete</button>
              </div></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
