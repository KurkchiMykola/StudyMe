function getZonedParts(date: Date, timeZone: string) {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).formatToParts(date)
  return Object.fromEntries(parts.map((part) => [part.type, part.value]))
}

export function toDateTimeLocal(value: string | null, timeZone: string) {
  if (!value) return ''
  const parts = getZonedParts(new Date(value), timeZone)
  return `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}`
}

export function fromDateTimeLocal(value: string, timeZone: string) {
  if (!value) return null
  const [datePart, timePart] = value.split('T')
  const [year, month, day] = datePart.split('-').map(Number)
  const [hour, minute] = timePart.split(':').map(Number)
  const targetUtc = Date.UTC(year, month - 1, day, hour, minute)
  let guess = targetUtc

  for (let iteration = 0; iteration < 3; iteration += 1) {
    const parts = getZonedParts(new Date(guess), timeZone)
    const displayedAsUtc = Date.UTC(
      Number(parts.year),
      Number(parts.month) - 1,
      Number(parts.day),
      Number(parts.hour),
      Number(parts.minute),
    )
    guess += targetUtc - displayedAsUtc
  }

  return new Date(guess).toISOString()
}
