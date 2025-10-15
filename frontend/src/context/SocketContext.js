import React, { createContext, useContext, useEffect, useState } from 'react';
import { io } from 'socket.io-client';
import { useAuth } from './AuthContext';
import { toast } from 'sonner';

const SocketContext = createContext({});

export const useSocket = () => useContext(SocketContext);

export const SocketProvider = ({ children }) => {
  const { user } = useAuth();
  const [socket, setSocket] = useState(null);
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    if (user) {
      const socketInstance = io(process.env.REACT_APP_BACKEND_URL, {
        transports: ['websocket', 'polling'],
      });

      socketInstance.on('connect', () => {
        setConnected(true);
        socketInstance.emit('join_room', { user_id: user.id });
      });

      socketInstance.on('disconnect', () => {
        setConnected(false);
      });

      socketInstance.on('expense_added', (data) => {
        toast.success('New expense added!');
        window.dispatchEvent(new CustomEvent('expense_updated'));
      });

      socketInstance.on('expense_updated', (data) => {
        toast.info('Expense updated');
        window.dispatchEvent(new CustomEvent('expense_updated'));
      });

      socketInstance.on('expense_deleted', (data) => {
        toast.info('Expense deleted');
        window.dispatchEvent(new CustomEvent('expense_updated'));
      });

      socketInstance.on('income_added', (data) => {
        toast.success('New income added!');
        window.dispatchEvent(new CustomEvent('income_updated'));
      });

      socketInstance.on('budget_updated', (data) => {
        toast.info('Budget updated');
        window.dispatchEvent(new CustomEvent('budget_updated'));
      });

      setSocket(socketInstance);

      return () => {
        socketInstance.disconnect();
      };
    }
  }, [user]);

  const value = {
    socket,
    connected,
  };

  return <SocketContext.Provider value={value}>{children}</SocketContext.Provider>;
};