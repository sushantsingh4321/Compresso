"use client";

import { PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH } from "@compresso/shared-contracts";
import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { OAuthButtons } from "@/features/account/oauth-buttons";
import { useSignupMode } from "@/features/beta/api";
import { TextField } from "@/components/ui/field";
import { ApiError } from "@/lib/api";

import { safeNext, useLogin, useSignup } from "./session";

const loginSchema = z.object({
  email: z.email("Enter a valid email address."),
  password: z.string().min(1, "Enter your password.").max(PASSWORD_MAX_LENGTH),
});

const signupSchema = z.object({
  display_name: z.string().trim().max(120, "Use 120 characters or fewer.").optional(),
  email: z.email("Enter a valid email address."),
  password: z
    .string()
    .min(PASSWORD_MIN_LENGTH, `Use at least ${PASSWORD_MIN_LENGTH} characters.`)
    .max(PASSWORD_MAX_LENGTH, `Use ${PASSWORD_MAX_LENGTH} characters or fewer.`),
  invite_code: z.string().max(100).optional(),
});

type LoginValues = z.infer<typeof loginSchema>;
type SignupValues = z.infer<typeof signupSchema>;

function messageFor(error: unknown): string | null {
  if (!error) return null;
  if (error instanceof ApiError) return error.message;
  return "Something went wrong. Try again.";
}

function FormError({ error }: { error: unknown }) {
  const message = messageFor(error);
  if (!message) return null;
  return (
    <div role="alert" className="rounded-md border border-danger/30 bg-danger-soft px-3 py-2 text-[13px] text-danger">
      {message}
    </div>
  );
}

export function LoginForm() {
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"));
  const login = useLogin();
  const form = useForm<LoginValues>({ resolver: zodResolver(loginSchema) });

  const onSubmit = form.handleSubmit(async (values) => {
    try {
      await login.mutateAsync(values);
      router.replace(next);
    } catch {
      // Rendered from login.error.
    }
  });

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <OAuthButtons />
      <FormError error={login.error} />
      <TextField label="Email" type="email" autoComplete="email" autoFocus error={form.formState.errors.email?.message} {...form.register("email")} />
      <TextField label="Password" type="password" autoComplete="current-password" error={form.formState.errors.password?.message} {...form.register("password")} />
      <Button type="submit" variant="primary" loading={login.isPending} className="mt-1">
        Sign in
      </Button>
      <p className="text-center text-[13px] text-fg-muted">
        New to Compresso?{" "}
        <Link href={`/signup${next !== "/workspace" ? `?next=${encodeURIComponent(next)}` : ""}`} className="text-fg underline-offset-4 hover:underline">
          Create an account
        </Link>
      </p>
    </form>
  );
}

export function SignupForm() {
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNext(params.get("next"));
  const signup = useSignup();
  const mode = useSignupMode();
  const inviteOnly = mode.data?.mode === "invite";
  const form = useForm<SignupValues>({
    resolver: zodResolver(signupSchema),
    defaultValues: { invite_code: params.get("invite") ?? "" },
  });
  const invite = useWatch({ control: form.control, name: "invite_code" })?.trim() || null;

  const onSubmit = form.handleSubmit(async (values) => {
    try {
      await signup.mutateAsync({
        email: values.email,
        password: values.password,
        display_name: values.display_name || null,
        invite_code: inviteOnly ? values.invite_code?.trim() || null : null,
      });
      router.replace(next);
    } catch {
      // Rendered from signup.error.
    }
  });

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      {inviteOnly ? (
        <div className="rounded-md border border-accent/30 bg-accent/5 px-3 py-2 text-[13px] text-fg-muted">
          Compresso is in private beta. You need an invitation to create an account; existing accounts can{" "}
          <Link href="/login" className="text-fg underline-offset-4 hover:underline">
            sign in
          </Link>{" "}
          as usual.
        </div>
      ) : null}
      {inviteOnly ? (
        <TextField
          label="Invitation code"
          autoComplete="off"
          spellCheck={false}
          placeholder="inv_…"
          hint={invite ? "Also used if you continue with Google or GitHub." : "From the invitation link you were sent."}
          error={form.formState.errors.invite_code?.message}
          {...form.register("invite_code")}
        />
      ) : null}
      <OAuthButtons invite={inviteOnly ? invite : null} />
      <FormError error={signup.error} />
      <TextField label="Name (optional)" autoComplete="name" autoFocus error={form.formState.errors.display_name?.message} {...form.register("display_name")} />
      <TextField label="Email" type="email" autoComplete="email" error={form.formState.errors.email?.message} {...form.register("email")} />
      <TextField
        label="Password"
        type="password"
        autoComplete="new-password"
        hint={`At least ${PASSWORD_MIN_LENGTH} characters.`}
        error={form.formState.errors.password?.message}
        {...form.register("password")}
      />
      <Button type="submit" variant="primary" loading={signup.isPending} className="mt-1">
        Create account
      </Button>
      <p className="text-center text-[12px] text-fg-subtle">
        See what Compresso stores and why on the{" "}
        <Link href="/privacy" className="text-fg-muted underline-offset-4 hover:underline">
          Privacy
        </Link>{" "}
        page.
      </p>
      <p className="text-center text-[13px] text-fg-muted">
        Already have an account?{" "}
        <Link href="/login" className="text-fg underline-offset-4 hover:underline">
          Sign in
        </Link>
      </p>
    </form>
  );
}
