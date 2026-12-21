// Integrate the tangents of a flexible sheet from the bound edge outwards.
// Neighbouring strips share an edge, even as the outer edge curls faster.
export function curlGeometry(width, progress, count) {
  const step = width / count
  const bend = Math.sin(progress * Math.PI)
  let x = 0
  let z = 0
  return Array.from({length:count}, (_, i) => {
    const u = (i + 0.5) / count
    const angle = progress * Math.PI / 2 + bend * (u - .42) * 1.34
    const strip = {x, z, angle}
    x += Math.cos(angle) * step
    z += Math.sin(angle) * step
    return strip
  })
}

export function canCurl({motion, reduced, zoom, from, to, width, height}) {
  return motion && !reduced && zoom === 1 && Math.abs(from-to) === 1 &&
    width > 0 && height > 0 && width * height <= 5000000
}
