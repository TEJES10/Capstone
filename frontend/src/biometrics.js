// Captures keystroke + mouse events on an input element and aggregates them
// into the `BiometricSession` shape the backend expects.
import { useEffect, useRef, useCallback } from 'react'

export function useBiometricCapture() {
  const startRef = useRef(null)
  const keyEventsRef = useRef([])
  const mouseEventsRef = useRef([])
  const lastMoveRef = useRef(0)

  const reset = useCallback(() => {
    startRef.current = null
    keyEventsRef.current = []
    mouseEventsRef.current = []
    lastMoveRef.current = 0
  }, [])

  const ensureStart = () => {
    if (startRef.current == null) startRef.current = performance.now()
  }

  const handleKeyDown = useCallback((e) => {
    ensureStart()
    keyEventsRef.current.push({
      type: 'down',
      key: e.key,
      t: performance.now() - startRef.current,
    })
  }, [])

  const handleKeyUp = useCallback((e) => {
    ensureStart()
    keyEventsRef.current.push({
      type: 'up',
      key: e.key,
      t: performance.now() - startRef.current,
    })
  }, [])

  // Throttle mousemove to ~30 Hz to keep payload small
  const handleMouseMove = useCallback((e) => {
    ensureStart()
    const now = performance.now()
    if (now - lastMoveRef.current < 33) return
    lastMoveRef.current = now
    mouseEventsRef.current.push({
      type: 'move',
      x: e.clientX,
      y: e.clientY,
      t: now - startRef.current,
    })
  }, [])

  const handleClick = useCallback((e) => {
    ensureStart()
    mouseEventsRef.current.push({
      type: 'click',
      x: e.clientX,
      y: e.clientY,
      t: performance.now() - startRef.current,
    })
  }, [])

  // Attach mouse listeners globally so they're captured even outside the input
  useEffect(() => {
    window.addEventListener('mousemove', handleMouseMove)
    window.addEventListener('click', handleClick)
    return () => {
      window.removeEventListener('mousemove', handleMouseMove)
      window.removeEventListener('click', handleClick)
    }
  }, [handleMouseMove, handleClick])

  const buildSession = useCallback((typedText) => {
    const start = startRef.current ?? performance.now()
    const duration = performance.now() - start
    return {
      typed_text: typedText || '',
      duration_ms: duration,
      key_events: [...keyEventsRef.current],
      mouse_events: [...mouseEventsRef.current],
    }
  }, [])

  return {
    onKeyDown: handleKeyDown,
    onKeyUp: handleKeyUp,
    buildSession,
    reset,
  }
}
