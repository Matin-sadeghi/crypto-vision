'use client';
import { ApiError } from '@crypto/common';
import { tokenStore } from '@crypto/frontend-core';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import { toast } from 'sonner';
import { ROUTES } from '~/constants';
import { loginApi } from '../api';
import { AuthLoginFormData } from '../types';
import { authKeys } from './auth.query-name';

export const useLogin = () => {
  const queryClient = useQueryClient();
  const router = useRouter();
  const mutation = useMutation({
    mutationFn: loginApi,
    onSuccess: (res) => {
      if (!res.data) {
        toast.error('پاسخ ورود ناقص بود. دوباره تلاش کنید.');
        return;
      }

      tokenStore.set(res.data.access);
      queryClient.setQueryData(authKeys.currentUser(), res.data.user);
      toast.success('با موفقیت وارد شدید');
      router.replace(ROUTES.DASHBOARD.OVERVIEW);
    },
    onError: (e) => {
      toast.error(
        e instanceof ApiError && (e.status === 404 || e.status === 400)
          ? 'ایمیل یا رمز عبور اشتباه است'
          : 'ورود انجام نشد. اتصال را بررسی کنید و دوباره تلاش کنید.',
      );
    },
  });

  return {
    submit: (data: AuthLoginFormData) => mutation.mutate(data),
    loading: mutation.isPending,
  };
};
