/* ex08-filter: 흑백 이미지 필터 (23장 실습용)
 *
 * 사용: imgfilter <입력.pgm> <출력.pgm> <연산> [값]
 *   bright N    밝기: 모든 픽셀에 N을 더한다 (-255..255)
 *   contrast P  명암: 128을 기준으로 차이를 P% 배로 늘리거나 줄인다 (0..400)
 *   invert      반전: 255 - 값
 *   blur        흐리게: 3x3 평균, 가장자리 한 줄은 그대로 둔다
 *
 * 입력은 바이너리 PGM(P5, 최댓값 255)만 받는다.
 * 종료 코드: 0 성공, 1 사용법 오류, 2 파일 오류, 3 형식 오류
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_SIDE 4096

typedef struct {
    int width;
    int height;
    unsigned char *pixels;   /* width * height 바이트, 한 줄씩 위에서 아래로 */
} Image;

static int clamp(int v)
{
    if (v < 0)
        return 0;
    if (v > 255)
        return 255;
    return v;
}

static int load_pgm(const char *path, Image *img)
{
    FILE *fp = fopen(path, "rb");
    char magic[3];
    int maxval;

    if (fp == NULL) {
        fprintf(stderr, "Error: cannot open %s\n", path);
        return 2;
    }
    if (fscanf(fp, "%2s %d %d %d", magic, &img->width, &img->height, &maxval) != 4
        || strcmp(magic, "P5") != 0 || maxval != 255) {
        fprintf(stderr, "Error: not a P5 PGM file\n");
        fclose(fp);
        return 3;
    }
    if (img->width < 1 || img->width > MAX_SIDE
        || img->height < 1 || img->height > MAX_SIDE) {
        fprintf(stderr, "Error: bad image size\n");
        fclose(fp);
        return 3;
    }
    fgetc(fp);   /* 헤더 뒤 공백 한 글자 */

    img->pixels = malloc((size_t)img->width * img->height);
    if (img->pixels == NULL) {
        fclose(fp);
        return 2;
    }
    if (fread(img->pixels, 1, (size_t)img->width * img->height, fp)
        != (size_t)img->width * img->height) {
        fprintf(stderr, "Error: pixel data too short\n");
        free(img->pixels);
        fclose(fp);
        return 3;
    }
    fclose(fp);
    return 0;
}

static int save_pgm(const char *path, const Image *img)
{
    FILE *fp = fopen(path, "wb");

    if (fp == NULL) {
        fprintf(stderr, "Error: cannot write %s\n", path);
        return 2;
    }
    fprintf(fp, "P5\n%d %d\n255\n", img->width, img->height);
    fwrite(img->pixels, 1, (size_t)img->width * img->height, fp);
    fclose(fp);
    return 0;
}

/* 밝기·명암·반전은 픽셀 값만으로 결과가 정해지므로 256칸 표를 먼저 만든다 */
static void build_table(unsigned char *table, const char *op, int arg)
{
    int v;

    for (v = 0; v < 256; v++) {
        if (strcmp(op, "bright") == 0)
            table[v] = clamp(v + arg);
        else if (strcmp(op, "contrast") == 0)
            table[v] = clamp((v - 128) * arg / 100 + 128);
        else
            table[v] = 255 - v;
    }
}

static void apply_table(Image *img, const unsigned char *table)
{
    int i;
    int n = img->width * img->height;

    for (i = 0; i < n; i++)
        img->pixels[i] = table[img->pixels[i]];
}

/* 3x3 평균. 읽는 버퍼와 쓰는 버퍼를 나눠야 앞에서 바꾼 값이 뒤 계산에 섞이지 않는다 */
static int blur(Image *img)
{
    int x, y, dx, dy, sum;
    int w = img->width;
    int h = img->height;
    unsigned char *out = malloc((size_t)w * h);

    if (out == NULL)
        return 2;
    memcpy(out, img->pixels, (size_t)w * h);
    for (y = 1; y < h - 1; y++) {
        for (x = 1; x < w - 1; x++) {
            sum = 0;
            for (dy = -1; dy <= 1; dy++)
                for (dx = -1; dx <= 1; dx++)
                    sum += img->pixels[(y + dy) * w + (x + dx)];
            out[y * w + x] = sum / 9;
        }
    }
    free(img->pixels);
    img->pixels = out;
    return 0;
}

static void print_stats(const Image *img)
{
    int i;
    int n = img->width * img->height;
    int lo = 255, hi = 0;
    long total = 0;

    for (i = 0; i < n; i++) {
        if (img->pixels[i] < lo)
            lo = img->pixels[i];
        if (img->pixels[i] > hi)
            hi = img->pixels[i];
        total += img->pixels[i];
    }
    printf("min=%d max=%d mean=%ld\n", lo, hi, total / n);
}

int main(int argc, char *argv[])
{
    Image img;
    unsigned char table[256];
    const char *op;
    int arg = 0;
    int rc;

    if (argc < 4) {
        fprintf(stderr, "Usage: %s <in.pgm> <out.pgm> bright N|contrast P|invert|blur\n", argv[0]);
        return 1;
    }
    op = argv[3];
    if (strcmp(op, "bright") == 0 || strcmp(op, "contrast") == 0) {
        if (argc < 5) {
            fprintf(stderr, "Error: %s needs a value\n", op);
            return 1;
        }
        arg = atoi(argv[4]);
        if ((op[0] == 'b' && (arg < -255 || arg > 255))
            || (op[0] == 'c' && (arg < 0 || arg > 400))) {
            fprintf(stderr, "Error: value out of range\n");
            return 1;
        }
    } else if (strcmp(op, "invert") != 0 && strcmp(op, "blur") != 0) {
        fprintf(stderr, "Error: unknown operation %s\n", op);
        return 1;
    }

    rc = load_pgm(argv[1], &img);
    if (rc != 0)
        return rc;
    printf("size: %dx%d\n", img.width, img.height);
    printf("before: ");
    print_stats(&img);

    if (strcmp(op, "blur") == 0) {
        rc = blur(&img);
        if (rc != 0)
            return rc;
    } else {
        build_table(table, op, arg);
        apply_table(&img, table);
    }
    printf("after:  ");
    print_stats(&img);

    rc = save_pgm(argv[2], &img);
    free(img.pixels);
    return rc;
}
