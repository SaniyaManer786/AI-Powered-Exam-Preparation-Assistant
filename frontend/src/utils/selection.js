export function toggleCategorySelection(currentIds, categoryIds) {
  if (categoryIds.length === 0) return currentIds

  const allSelected = categoryIds.every((id) => currentIds.includes(id))
  if (allSelected) return currentIds.filter((id) => !categoryIds.includes(id))

  return [...new Set([...currentIds, ...categoryIds])]
}
