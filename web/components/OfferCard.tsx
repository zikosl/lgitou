import { Fragment, type ReactNode } from "react";

import { handleContact, phoneContact, postUrl, type Contact } from "../lib/contact.ts";
import { track } from "../lib/track.ts";
import { age, minimum, oldOffer, perPiece, price, unit } from "../lib/format.ts";
import type { Dictionary, Lang } from "../lib/i18n.ts";
import type { Offer } from "../lib/types.ts";
import { wilaya } from "../lib/wilayas.ts";
import { CopyButton } from "./CopyButton.tsx";
import { Photo } from "./Photo.tsx";
import { ReportButton } from "./ReportButton.tsx";
import { SaveButton } from "./SaveButton.tsx";

const external = { target: "_blank", rel: "noopener noreferrer" } as const;

function label(text: Dictionary, contact: Contact) {
  if (contact.kind === "call") {
    return (
      <>
        {text.call} <bdi dir="ltr">{contact.label}</bdi>
      </>
    );
  }
  if (contact.kind === "whatsapp") return <bdi>WhatsApp</bdi>;
  if (contact.kind === "telegram") return <bdi>Telegram</bdi>;
  return <bdi>{contact.label}</bdi>;
}

// Each value on its own, so that they follow the direction of the page.
function list(lang: Lang, values: string[]) {
  return values.map((value, index) => (
    <Fragment key={value}>
      {index > 0 && (lang === "ar" ? "، " : ", ")}
      <bdi>{value}</bdi>
    </Fragment>
  ));
}

export function OfferCard({
  lang,
  text,
  offer,
  removal,
}: {
  lang: Lang;
  text: Dictionary;
  offer: Offer;
  // In the saved list: the button that removes it, instead of the save button.
  removal?: ReactNode;
}) {
  const contacts = offer.contact_phones.map(phoneContact);
  if (offer.contact_handle) contacts.push(handleContact(offer.contact_handle));
  const source = postUrl(offer.post_url);
  const each = perPiece(lang, offer);
  const carton = offer.price_unit === "carton" && !offer.units_per_price;
  const least = minimum(lang, offer);
  const { sizes = [], colors = [] } = offer.variants;

  return (
    <li className="offer">
      <div className="row">
        {offer.image_url ? (
          <Photo
            src={`/api${offer.image_url}`}
            alt={offer.title ?? text.noTitle}
            zoomLabel={text.zoom}
            closeLabel={text.close}
          />
        ) : (
          <div className="no-photo">{text.noPhoto}</div>
        )}
        <div className="facts">
          {offer.price_dzd === null ? (
            <p className="price missing">{text.priceMissing}</p>
          ) : (
            <p className="price">
              <bdi>{price(lang, offer.price_dzd)}</bdi>{" "}
              <small>{carton ? text.cartonUnknown : unit(lang, offer)}</small>
            </p>
          )}
          {each && <p>{each}</p>}
          {offer.title && (
            <p className="title" dir="auto">
              {offer.title}
            </p>
          )}
          <p className="meta">
            {offer.min_qty !== null && (
              <span className="min-qty">
                {/* Without a unit in the post, the seller is asked to check. */}
                {text.minQty}: {least ?? `${offer.min_qty} (${text.minQtyUnit})`}
              </span>
            )}
            {offer.wilaya_code !== null && <span>{wilaya(lang, offer.wilaya_code)}</span>}
            <span>{age(lang, offer.age_days)}</span>
          </p>
        </div>
      </div>
      {(sizes.length > 0 || colors.length > 0) && (
        <p className="variants">
          {sizes.length > 0 && (
            <>
              {text.sizes}: {list(lang, sizes)}
            </>
          )}
          {sizes.length > 0 && colors.length > 0 && " · "}
          {colors.length > 0 && (
            <>
              {text.colors}: {list(lang, colors)}
            </>
          )}
        </p>
      )}
      {offer.old && <p className="old-badge">{oldOffer(lang, offer.age_days)}</p>}
      <p className="seller">
        {offer.wholesaler && <bdi>{offer.wholesaler}</bdi>}
        <bdi dir="ltr">@{offer.channel}</bdi>
      </p>
      <div className="actions">
        {contacts.map((contact) =>
          contact.href ? (
            <Fragment key={contact.href}>
              <a
                className={`contact ${contact.kind}`}
                href={contact.href}
                // The event carries no number, no link and no name.
                onClick={() => track("Contact")}
                {...(contact.kind === "call" ? {} : external)}
              >
                <span>{label(text, contact)}</span>
              </a>
              {/* Right after its own number, when there are several. */}
              {contact.kind === "call" && (
                <CopyButton
                  value={contact.label.replace(/\s/g, "")}
                  label={text.copy}
                  done={text.copied}
                />
              )}
            </Fragment>
          ) : (
            <span key={contact.label} className="contact plain">
              <bdi>{contact.label}</bdi>
            </span>
          ),
        )}
        {contacts.length === 0 && <span className="hint">{text.noContact}</span>}
        {source && (
          <a className="source" href={source} {...external}>
            {text.source}
          </a>
        )}
      </div>
      <div className="actions">
        {removal ?? <SaveButton text={text} offerId={offer.id} />}
        <ReportButton text={text} offerId={offer.id} />
      </div>
    </li>
  );
}
