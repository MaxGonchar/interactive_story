import { useEffect, useRef } from 'react'

export default function useInlineEditResize(editing, draft) {
  const textareaRef = useRef(null)
  const editBlockRef = useRef(null)

  useEffect(() => {
    if (editing && textareaRef.current) {
      const textarea = textareaRef.current
      textarea.style.height = 'auto'
      textarea.style.height = `${textarea.scrollHeight}px`
      editBlockRef.current?.scrollIntoView?.({ block: 'nearest' })
    }
  }, [editing, draft])

  return { textareaRef, editBlockRef }
}
