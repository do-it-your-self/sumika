import { expect, test } from "vitest";
import { chooseFiles } from "../../src/property-documents/choose-files";
import { describeSize, MB } from "../../src/property-documents/file-kinds";

function file(name: string, type: string, size = 1) {
  const made = new File([], name, { type, lastModified: 0 });
  Object.defineProperty(made, "size", { value: size });
  return made;
}

test("PDF と画像だけを、100 MB まで足す", () => {
  const plan = file("図面.pdf", "application/pdf", 100 * MB);
  const photo = file("居間.jpg", "image/jpeg");
  const tooLarge = file("一式.pdf", "application/pdf", 100 * MB + 1);
  const movie = file("内見.mp4", "video/mp4");

  const { chosen, refusals } = chooseFiles([plan], [tooLarge, photo, movie]);

  expect(chosen).toEqual([plan, photo]);
  expect(refusals).toEqual([
    "「一式.pdf」は大きすぎます。1 つ 100 MB までにしてください",
    "「内見.mp4」は添えられません。PDF か画像（JPEG、PNG、WebP）にしてください",
  ]);
});

test("同じファイルをもう一度選んでも、1 つだけにする", () => {
  const plan = file("図面.pdf", "application/pdf");
  const again = file("図面.pdf", "application/pdf");
  const revised = file("図面.pdf", "application/pdf", 2);

  expect(chooseFiles([plan], [again, revised])).toEqual({
    chosen: [plan, revised],
    refusals: [],
  });
});

test.each([
  [1, "1 KB"],
  [312 * 1024, "312 KB"],
  [24.8 * MB, "24.8 MB"],
])("%d バイトを、読みやすい大きさで書く", (bytes, text) => {
  expect(describeSize(bytes)).toBe(text);
});
