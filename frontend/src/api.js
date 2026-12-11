export async function api(path, options = {}) {
  let response
  try {
    response = await fetch(`/api${path}`, {
      ...options,
      headers: { 'Content-Type': 'application/json', ...options.headers },
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new Error('Cannot reach Vendalyt. Check your connection and try again.')
  }
  if (response.status === 204) return null
  let data
  try {
    data = await response.json()
  } catch {
    throw new Error('The server returned an unreadable response. Please try again.')
  }
  if (!response.ok) throw new Error(data.error || 'The request failed. Please try again.')
  return data
}

export const currency = (value) => new Intl.NumberFormat('en-US', {
  style: 'currency', currency: 'USD',
}).format(value)
