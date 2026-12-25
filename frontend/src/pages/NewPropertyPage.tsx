import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  type MouseEvent,
  type ReactNode,
  type SubmitEvent,
  useState,
} from "react";
import { Link } from "react-router";
import { createProperty, type NewProperty } from "../api";
import { focusOnShow } from "../property-registration/focus-on-show";
import { ListingFields } from "../property-registration/ListingFields";
import { PropertyConfirmation } from "../property-registration/PropertyConfirmation";
import { PropertyFields } from "../property-registration/PropertyFields";
import {
  describeFailure,
  readNewProperty,
} from "../property-registration/property-form";
import { RegistrationComplete } from "../property-registration/RegistrationComplete";
import { RegistrationProgress } from "../property-registration/RegistrationProgress";
import { ScanPicker } from "../property-registration/ScanPicker";
import { StepList } from "../property-registration/StepList";

const STEPS = ["物件の情報", "価格と公開", "スキャン", "確認"];
const SCAN_STEP = 2;
const CONFIRMATION_STEP = 3;
/** すぐに登録できても、登録中の画面が一瞬で消えてちらつかないように、見せておく時間 */
const PROGRESS_MS = 700;

/** 不動産会社が、何歩かに分けて物件を入力し、登録する画面。 */
export function NewPropertyPage() {
  const queryClient = useQueryClient();
  const [step, setStep] = useState(0);
  const [noScan, setNoScan] = useState(false);
  /** 確認の歩で見せて、そのまま送る物件 */
  const [property, setProperty] = useState<NewProperty>();
  const registration = useMutation({
    mutationFn: async (body: NewProperty) => {
      const [{ data }] = await Promise.all([
        createProperty({ body, throwOnError: true }),
        new Promise((resolve) => setTimeout(resolve, PROGRESS_MS)),
      ]);
      return data;
    },
  });

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (step === CONFIRMATION_STEP) {
      // 押した直後は、まだボタンが押せる。続けて押しても、1 回だけ登録する
      if (property && !queryClient.isMutating()) registration.mutate(property);
      return;
    }
    if (step === SCAN_STEP) {
      const entered = readNewProperty(new FormData(event.currentTarget));
      if (entered.scans.length === 0) {
        setNoScan(true);
        return;
      }
      setProperty(entered);
    }
    setStep(step + 1);
  }

  function goBack() {
    setStep(step - 1);
    registration.reset();
  }

  if (registration.isSuccess)
    return <RegistrationComplete property={registration.data} />;
  return (
    <div className="mx-auto w-full max-w-2xl">
      {registration.isPending && <RegistrationProgress />}
      {/* 失敗したときに入力が残るように、送っている間も消さずに隠す */}
      <form
        hidden={registration.isPending}
        onSubmit={submit}
        onChange={() => setNoScan(false)}
        className="grid gap-6"
      >
        <h1 className="font-bold text-2xl">物件を登録する</h1>
        <StepList names={STEPS} current={step} />
        <div className="grid gap-5 rounded-2xl bg-panel p-4 sm:p-6">
          <h2
            key={step}
            ref={focusOnShow}
            tabIndex={-1}
            className="font-bold text-xl outline-none"
          >
            {STEPS[step]}
          </h2>
          <Step index={0} current={step}>
            <PropertyFields />
          </Step>
          <Step index={1} current={step}>
            <ListingFields />
          </Step>
          <Step index={SCAN_STEP} current={step}>
            <ScanPicker />
          </Step>
          {step === CONFIRMATION_STEP && property && (
            <PropertyConfirmation property={property} />
          )}
        </div>
        <div className="grid gap-2">
          {/* 文が出てもボタンが動かないように、場所を空けておく */}
          <p role="alert" className="min-h-10 text-alert text-sm">
            {noScan && "見せるスキャンを選んでください"}
            {registration.isError && describeFailure(registration.error)}
          </p>
          <div className="flex items-center justify-between gap-6">
            {step === 0 && (
              <Link to="/" className="leading-10 underline">
                やめる
              </Link>
            )}
            {step > 0 && (
              <button
                type="button"
                onClick={goBack}
                className="cursor-pointer leading-10 underline"
              >
                戻る
              </button>
            )}
            <button
              type="submit"
              onClick={ignoreRepeatedClick}
              className="rounded-lg bg-accent px-5 py-3 font-bold text-background"
            >
              {step < CONFIRMATION_STEP && "次へ"}
              {step === CONFIRMATION_STEP && "登録する"}
            </button>
          </div>
        </div>
      </form>
    </div>
  );
}

/** 「次へ」を 2 回続けて押したときに、確認を見ないまま登録しないようにする。 */
function ignoreRepeatedClick(event: MouseEvent) {
  if (event.detail > 1) event.preventDefault();
}

interface StepProps {
  index: number;
  /** 今の歩が、何番目か */
  current: number;
  children: ReactNode;
}

/** 1 歩分の入力欄。ほかの歩にいる間も、入力を残すために、消さずに隠す。 */
function Step({ index, current, children }: StepProps) {
  return (
    <fieldset
      hidden={index !== current}
      // まだ見せていない欄の誤りで、送信が止まらないようにする
      disabled={index > current}
      className="grid min-w-0 gap-5"
    >
      {children}
    </fieldset>
  );
}
