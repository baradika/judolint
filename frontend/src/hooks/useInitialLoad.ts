import { useEffect } from 'react'

export function useInitialLoad(load: () => void | Promise<void>): void {
  useEffect(() => {
    void load()
  }, [load])
}
