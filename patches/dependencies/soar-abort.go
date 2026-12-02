package soar

import "net"

// Abort terminates a stream immediately without delivering unsent data.
// CloseWrite continues to provide the original graceful FIN semantics.
// Compatibility backport for the explicitly pinned e18587bc9fb6 revision.
func (c *Conn) Abort() error {
	st, s := c.st, c.st.s
	s.mu.Lock()
	if _, active := s.streams[st.id]; active && !st.reset {
		st.rbuf = nil
		st.abort(net.ErrClosed)
		s.queueCtrl(ctrl{typ: frReset, id: st.id})
		s.maybeRemove(st)
	}
	s.mu.Unlock()
	s.wake()
	return nil
}
