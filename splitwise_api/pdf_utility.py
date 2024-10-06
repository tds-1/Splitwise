import io

import fitz
from pdf2image import convert_from_bytes
from PIL import Image

from splitwise_api.google_vision import GoogleVision


class PdfUtils:
    @classmethod
    def get_png_from_pdf(cls, pdf):
        images = convert_from_bytes(pdf)
        batch_size = 5
        image_batches = []

        # Split images into batches of 5
        for i in range(0, len(images), batch_size):
            batch_images = images[i : i + batch_size]

            if len(batch_images) == 1:
                image = batch_images[0]
            else:
                widths, heights = zip(*(im.size for im in batch_images))
                max_width = max(widths)
                total_height = sum(heights)
                image = Image.new("RGB", (max_width, total_height))

                y_offset = 0
                change_in_height = 0
                for index, im in enumerate(batch_images):
                    pixels = im.load()
                    if index == len(batch_images) - 1:
                        # Last image in the batch, crop extra whitespace. Start from bottom and stop at first non-white pixel
                        y = im.height - 1
                        while y > 0:
                            if any(pixels[x, y] != (255, 255, 255) for x in range(im.width - 1)):
                                break
                            y -= 1

                        change_in_height = im.height - y - 25  # Keeping 25 pixel padding

                    image.paste(im, (0, y_offset))
                    y_offset += im.size[1]
                if change_in_height:
                    image = image.crop((0, 0, image.width, image.height - change_in_height - 5))

            image_batches.append(image)

        return image_batches

    @staticmethod
    def extract_text_from_pdf(file_content, direct_convert=False):
        pdf_list = []
        if direct_convert:
            pdf_text = ""
            pdf_document = fitz.open(stream=file_content, filetype="pdf")
            for page_num in range(pdf_document.page_count):
                page = pdf_document.load_page(page_num)
                pdf_text += page.get_text("text") + "\n"
        else:
            images = PdfUtils.get_png_from_pdf(file_content)
            pdf_text = ""
            for image in images:
                image_file = io.BytesIO()
                image.save(image_file, format="PNG")
                vision = GoogleVision()
                text, _ = vision.extract_text_vision(image_file)
                pdf_text += text + "\n"
                pdf_list.append(text)

        return pdf_text, pdf_list
