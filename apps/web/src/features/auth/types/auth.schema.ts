import { z } from 'zod';

export const authLoginSchema = z.object({
  email: z.email('ایمیل معتبر وارد کنید').trim(),
  password: z.string().min(8, 'رمز عبور باید حداقل ۸ کاراکتر باشد'),
});

export type AuthLoginFormData = z.infer<typeof authLoginSchema>;
