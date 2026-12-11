import { currency } from '../api'

export default function SalesTable({ sales, busy, onEdit, onDelete }) {
  if (!sales.length) return <p className="empty">No sales yet. Record a sale when an item finds its next owner.</p>
  return (
    <div className="table-scroll"><table>
      <caption className="sr-only">Recorded sales and realized profits</caption>
      <thead><tr><th scope="col">Item</th><th scope="col">Platform</th><th scope="col">Sale price</th><th scope="col">Fee</th><th scope="col">Shipping</th><th scope="col">Net profit</th><th scope="col">Margin</th><th scope="col">Sold on</th><th scope="col">Actions</th></tr></thead>
      <tbody>{sales.map((sale) => <tr key={sale.id}>
        <td><strong>{sale.item_name}</strong></td><td>{sale.platform_name}</td>
        <td className="money">{currency(sale.sale_price)}</td><td>{currency(sale.platform_fee)}</td>
        <td>{currency(sale.shipping_cost)}</td><td className={Number(sale.net_profit) < 0 ? 'danger money' : 'money'}>{currency(sale.net_profit)}</td>
        <td>{sale.profit_margin}%</td><td><time dateTime={sale.sale_date}>{sale.sale_date}</time></td>
        <td><div className="row-actions">
          <button disabled={busy} onClick={() => onEdit(sale)} aria-label={`Edit sale for ${sale.item_name}`}>Edit sale</button>
          <button className="danger" disabled={busy} onClick={() => onDelete(sale)} aria-label={`Delete sale for ${sale.item_name}`}>Delete sale</button>
        </div></td>
      </tr>)}</tbody>
    </table></div>
  )
}
