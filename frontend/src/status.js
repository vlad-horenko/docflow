// Довідники та правила відображення статусів документа.

export const STATUS_LABELS = {
  draft: "Чернетка",
  in_review: "На погодженні",
  approved: "Погоджено",
  rejected: "Відхилено",
};

export const TYPE_LABELS = {
  contract: "Договір",
  invoice: "Рахунок",
  order: "Наказ",
  act: "Акт",
  letter: "Лист",
};

// Дії, доступні користувачу для документа в певному статусі
// (дзеркало скінченного автомата на бекенді).
export function availableActions(status) {
  switch (status) {
    case "draft":
    case "rejected":
      return ["submit"];
    case "in_review":
      return ["approve", "reject"];
    default:
      return [];
  }
}

export const ACTION_LABELS = {
  submit: "Подати на погодження",
  approve: "Погодити",
  reject: "Відхилити",
};
